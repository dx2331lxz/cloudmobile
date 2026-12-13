import asyncio
import io
import os
import re
import shlex
import time
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, Response
from PIL import Image
from pydantic import BaseModel, Field, ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.websockets import WebSocketState

app = FastAPI(title="CloudMobile ReDroid")
allowed_hosts = {"localhost", "127.0.0.1", os.environ.get("CLOUDMOBILE_BIND", "127.0.0.1")}
app.add_middleware(TrustedHostMiddleware, allowed_hosts=sorted(allowed_hosts))
address = os.environ.get("ANDROID_ADB_ADDRESS", "android:5555")
connection_lock = asyncio.Lock()
frame_lock = asyncio.Lock()
last_frame: tuple[float, bytes] | None = None


class Tap(BaseModel):
    x: int = Field(ge=0)
    y: int = Field(ge=0)


class Swipe(BaseModel):
    x1: int = Field(ge=0)
    y1: int = Field(ge=0)
    x2: int = Field(ge=0)
    y2: int = Field(ge=0)
    duration_ms: int = Field(default=300, ge=0, le=10000)


class Key(BaseModel):
    keycode: int | str


class Shell(BaseModel):
    command: str = Field(min_length=1, max_length=8192)
    timeout: float = Field(default=30, gt=0, le=60)


async def run_adb(*args: str, timeout: float = 5) -> tuple[int, bytes, bytes]:
    try:
        proc = await asyncio.create_subprocess_exec(
            "adb", *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
    except OSError as exc:
        raise HTTPException(503, "ADB 无法启动") from exc
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout)
    except (TimeoutError, asyncio.CancelledError) as exc:
        if proc.returncode is None:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
        await proc.communicate()
        if isinstance(exc, TimeoutError):
            raise HTTPException(504, "ADB 操作超时") from exc
        raise
    return proc.returncode, stdout, stderr


async def android(*args: str, timeout: float = 5) -> tuple[int, bytes, bytes]:
    cmd = ("-s", address)
    async with connection_lock:
        code, state, _ = await run_adb(*cmd, "get-state")
        if code != 0 or state.strip() != b"device":
            await run_adb("disconnect", address)
            await run_adb("connect", address)
            code, state, _ = await run_adb(*cmd, "get-state")
            if code != 0 or state.strip() != b"device":
                raise HTTPException(503, "ReDroid 的 ADB 尚未就绪")
    return await run_adb(*cmd, *args, timeout=timeout)


async def shell(command: str, timeout: float = 10) -> dict:
    started = time.monotonic()
    code, stdout, stderr = await android("shell", command, timeout=timeout)
    return {
        "exit_code": code,
        "stdout": stdout.decode(errors="replace"),
        "stderr": stderr.decode(errors="replace"),
        "elapsed_ms": round((time.monotonic() - started) * 1000, 1),
    }


def jpeg(png: bytes) -> bytes:
    try:
        with Image.open(io.BytesIO(png)) as image, io.BytesIO() as output:
            image.convert("RGB").save(output, format="JPEG", quality=85)
            return output.getvalue()
    except OSError as exc:
        raise HTTPException(502, "ReDroid 截图无法解码") from exc


async def screenshot() -> bytes:
    code, png, _ = await android("exec-out", "screencap", "-p", timeout=10)
    if code != 0 or not png.startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(502, "ReDroid 截图失败")
    return png


async def screen_jpeg() -> bytes:
    global last_frame
    async with frame_lock:
        if last_frame and time.monotonic() - last_frame[0] < 0.15:
            return last_frame[1]
        frame = await asyncio.to_thread(jpeg, await screenshot())
        last_frame = time.monotonic(), frame
        return frame


def same_origin(host: str | None, origin: str | None) -> bool:
    return origin is None or origin in (f"http://{host}", f"https://{host}")


@app.middleware("http")
async def verify_origin(request: Request, call_next):
    if request.method not in ("HEAD", "GET", "OPTIONS") and not same_origin(
        request.headers.get("host"), request.headers.get("origin")
    ):
        return Response(status_code=403)
    return await call_next(request)


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(Path(__file__).with_name("index.html"))


@app.get("/api/device")
async def device():
    result = await shell(
        "getprop ro.product.model; getprop ro.build.version.release; "
        "getprop ro.product.cpu.abi; getprop sys.boot_completed; wm size; wm density"
    )
    lines = result["stdout"].splitlines()
    sizes = re.findall(r"(?:Physical|Override) size: (\d+)x(\d+)", result["stdout"])
    densities = re.findall(r"(?:Physical|Override) density: (\d+)", result["stdout"])
    if result["exit_code"] != 0 or len(lines) < 4 or lines[3] != "1" or not sizes or not densities:
        raise HTTPException(503, "ReDroid 正在启动")
    width, height = map(int, sizes[-1])
    return {
        "model": lines[0], "android_version": lines[1], "abi": lines[2],
        "container": "android", "width": width, "height": height, "dpi": int(densities[-1]),
    }


@app.get("/api/screenshot")
async def frame(format: Literal["png", "jpeg"] = "png"):
    data = await screenshot() if format == "png" else await screen_jpeg()
    return Response(data, media_type=f"image/{format}", headers={"Cache-Control": "no-store"})


@app.post("/api/tap")
async def tap(point: Tap):
    return await shell(f"input tap {point.x} {point.y}")


@app.post("/api/swipe")
async def swipe(gesture: Swipe):
    return await shell(
        f"input swipe {gesture.x1} {gesture.y1} {gesture.x2} {gesture.y2} {gesture.duration_ms}"
    )


@app.post("/api/keyevent")
async def keyevent(key: Key):
    code = str(key.keycode)
    if not re.fullmatch(r"[A-Za-z0-9_]+", code):
        raise HTTPException(422, "无效的按键代码")
    return await shell(f"input keyevent {shlex.quote(code)}")


@app.post("/api/shell")
async def execute(request: Shell):
    return await shell(request.command, timeout=request.timeout)


@app.websocket("/ws/screen")
async def stream(ws: WebSocket):
    if not same_origin(ws.headers.get("host"), ws.headers.get("origin")):
        await ws.close(code=1008)
        return
    await ws.accept()

    async def send_frames():
        while True:
            await ws.send_bytes(await screen_jpeg())
            await asyncio.sleep(0.15)

    async def receive_input():
        while True:
            message = await ws.receive_json()
            if not isinstance(message, dict):
                await ws.close(code=1003)
                return
            actions = {"tap": (Tap, tap), "swipe": (Swipe, swipe), "keyevent": (Key, keyevent)}
            try:
                model, action = actions[message.get("type")]
                result = await action(model.model_validate(message))
                await ws.send_json(result)
            except (KeyError, TypeError, ValidationError, HTTPException):
                await ws.send_json({"exit_code": 1, "stderr": "操作失败"})

    tasks = [asyncio.create_task(send_frames()), asyncio.create_task(receive_input())]
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    except WebSocketDisconnect:
        pass
    except (HTTPException, OSError, ValueError):
        if ws.application_state == WebSocketState.CONNECTED and ws.client_state == WebSocketState.CONNECTED:
            await ws.close(code=1013)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
