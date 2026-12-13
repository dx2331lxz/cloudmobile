"""Exercise the existing HTTP contract without starting ADB or contacting a device."""

import unittest
from unittest.mock import patch

import httpx

from console import main


class ConsoleTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.client = await self.enterAsyncContext(
            httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://localhost")
        )
        self.adb = self.enterContext(patch.object(main, "run_adb"))
        self.shell = self.enterContext(patch.object(main, "shell"))

    def tearDown(self):
        self.adb.assert_not_called()

    async def test_override_display_wins(self):
        self.shell.return_value = {
            "exit_code": 0,
            "stdout": (
                "test-device\n17\nx86_64\n1\nPhysical size: 1080x1920\n"
                "Override size: 720x1280\nPhysical density: 480\nOverride density: 320\n"
            ),
        }
        result = await self.client.get("/api/device")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json(), {
            "model": "test-device", "android_version": "17", "abi": "x86_64",
            "container": "android", "width": 720, "height": 1280, "dpi": 320,
        })

    async def test_incomplete_boot_is_unavailable(self):
        self.shell.return_value = {
            "exit_code": 0,
            "stdout": "test\n16\nx86_64\n0\nPhysical size: 720x1280\nPhysical density: 320\n",
        }
        response = await self.client.get("/api/device")
        self.assertEqual(response.status_code, 503)

    async def test_cross_origin_input_is_rejected(self):
        result = await self.client.post(
            "/api/tap", json={"x": 1, "y": 3}, headers={"Origin": "https://example.org"}
        )
        self.assertEqual(result.status_code, 403)
        self.shell.assert_not_called()

    async def test_invalid_input_never_reaches_device(self):
        for name, value in [("tap", {"x": -1, "y": 0}), ("keyevent", {"keycode": "two words"})]:
            with self.subTest(name=name):
                response = await self.client.post("/api/" + name, json=value)
                self.assertEqual(response.status_code, 422)
        self.shell.assert_not_called()
