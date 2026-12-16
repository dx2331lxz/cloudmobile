// Isolated 64-bit Android executable. Use the platform loaders, never link a driver directly.
#include <EGL/egl.h>
#include <GLES2/gl2.h>
#include <android-base/properties.h>
#include <android/os/IServiceManager.h>
#include <binder/ProcessState.h>
#include <dirent.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <unistd.h>
#include <vulkan/vulkan.h>

#include <cstdio>
#include <cstdlib>
#include <cerrno>
#include <cstring>
#include <string>
#include <string_view>

namespace {
constexpr int kWidth = 23;
constexpr int kHeight = 13;

bool expectedDrm() {
    const char* node = getenv("CM17_VKMS_NODE");
    if (!node) return access("/dev/dri", F_OK) == -1 && errno == ENOENT;
    unsigned number = 0;
    if (sscanf(node, "/dev/dri/card%u", &number) != 1 || number >= 64) return false;
    const std::string name = "card" + std::to_string(number);
    struct stat st{};
    if ("/dev/dri/" + name != node || lstat(node, &st) || !S_ISCHR(st.st_mode) ||
        major(st.st_rdev) != 226 || minor(st.st_rdev) != number) return false;
    char path[PATH_MAX];
    if (!realpath(("/sys/class/drm/" + name).c_str(), path) ||
        "/sys/devices/platform/vkms/drm/" + name != path) return false;
    DIR* dir = opendir("/dev/dri");
    if (!dir) return false;
    int count = 0;
    while (const auto* entry = readdir(dir)) {
        if (!strcmp(entry->d_name, ".") || !strcmp(entry->d_name, "..")) continue;
        count += name == entry->d_name ? 1 : 2;
    }
    closedir(dir);
    return count == 1;
}

int enumerate() {
    VkInstanceCreateInfo info{};
    info.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO;
    VkInstance instance = VK_NULL_HANDLE;
    const auto result = vkCreateInstance(&info, nullptr, &instance);
    if (result != VK_SUCCESS) {
        fprintf(stderr, "vkCreateInstance error=%d\n", result);
        return 10;
    }
    uint32_t count = 0;
    if (vkEnumeratePhysicalDevices(instance, &count, nullptr) != VK_SUCCESS) return 11;
    fprintf(stderr, "Vulkan devices=%u\n", count);
    if (count == 0) {
        vkDestroyInstance(instance, nullptr);
        return 20;
    }
    VkPhysicalDevice device = VK_NULL_HANDLE;
    if (count != 1 || vkEnumeratePhysicalDevices(instance, &count, &device) != VK_SUCCESS ||
        count != 1 || !device) return 12;
    VkPhysicalDeviceProperties props{};
    vkGetPhysicalDeviceProperties(device, &props);
    vkDestroyInstance(instance, nullptr);
    if (props.deviceType != VK_PHYSICAL_DEVICE_TYPE_CPU) return 13;
    fprintf(stderr, "Vulkan CPU %s\n", props.deviceName);
    return 0;
}

GLuint shader(GLenum type, const char* text) {
    GLuint id = glCreateShader(type);
    glShaderSource(id, 1, &text, nullptr);
    glCompileShader(id);
    GLint ok = 0;
    glGetShaderiv(id, GL_COMPILE_STATUS, &ok);
    if (!ok) {
        GLchar error[512]{};
        glGetShaderInfoLog(id, sizeof(error), nullptr, error);
        fprintf(stderr, "shader compile failed %s\n", error);
        return 0;
    }
    return id;
}

int glTest() {
    const GLubyte* renderer = glGetString(GL_RENDERER);
    if (!renderer) return 31;
    fprintf(stderr, "GL renderer %s\n", reinterpret_cast<const char*>(renderer));
    GLuint vert = shader(GL_VERTEX_SHADER,
                         "attribute vec2 pos;void main(){gl_Position=vec4(pos,0.,1.);}");
    GLuint frag = shader(GL_FRAGMENT_SHADER, R"(
        precision mediump float;
        uniform vec3 pattern;
        void main() {
            vec2 rg = step(pattern.xy, gl_FragCoord.xy);
            gl_FragColor = vec4(rg, mod(rg.x + rg.y + pattern.z, 2.0), 1.0);
        })");
    if (!vert || !frag) return 32;
    GLuint program = glCreateProgram();
    glAttachShader(program, vert);
    glAttachShader(program, frag);
    glBindAttribLocation(program, 0, "pos");
    glLinkProgram(program);
    GLint ok = 0;
    glGetProgramiv(program, GL_LINK_STATUS, &ok);
    if (!ok) return 33;
    glUseProgram(program);
    GLint pattern = glGetUniformLocation(program, "pattern");
    if (pattern < 0) return 34;
    // Cover the Pbuffer with a single triangle. GL readback starts at the bottom-left.
    constexpr GLfloat triangle[] = {-1, -1, 3, -1, -1, 3};
    GLuint buffer = 0;
    glGenBuffers(1, &buffer);
    glBindBuffer(GL_ARRAY_BUFFER, buffer);
    glBufferData(GL_ARRAY_BUFFER, sizeof(triangle), triangle, GL_STATIC_DRAW);
    glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 0, nullptr);
    glEnableVertexAttribArray(0);
    glDisable(GL_DITHER);
    glViewport(0, 0, kWidth, kHeight);
    if (glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE ||
        glGetError() != GL_NO_ERROR) return 35;
    for (int i = 0; i < 2; ++i) {
        glUniform3f(pattern, i ? 15.f : 7.f, i ? 9.f : 5.f, static_cast<float>(i));
        glDrawArrays(GL_TRIANGLES, 0, 3);
        GLubyte pixels[kWidth * kHeight * 4]{};
        glReadPixels(0, 0, kWidth, kHeight, GL_RGBA, GL_UNSIGNED_BYTE, pixels);
        glFinish();
        if (glGetError() != GL_NO_ERROR || fwrite(pixels, 1, sizeof(pixels), stdout) != sizeof(pixels))
            return 36;
    }
    glDeleteBuffers(1, &buffer);
    glDeleteShader(vert);
    glDeleteShader(frag);
    glUseProgram(0);
    glDeleteProgram(program);
    if (glGetError() != GL_NO_ERROR || eglGetError() != EGL_SUCCESS || fflush(stdout)) return 37;
    fprintf(stderr, "readback pid=%d\n", getpid());
    // Let the host compare this process's mapped inodes before releasing the context.
    return getchar() == 'K' ? 0 : 38;
}

int render() {
    if (int result = enumerate()) return result;
    EGLDisplay display = eglGetDisplay(EGL_DEFAULT_DISPLAY);
    EGLint major = 0, minor = 0;
    if (display == EGL_NO_DISPLAY || !eglInitialize(display, &major, &minor)) return 21;
    fprintf(stderr, "EGL %d.%d\n", major, minor);
    const EGLint format[] = {EGL_SURFACE_TYPE, EGL_PBUFFER_BIT, EGL_RENDERABLE_TYPE,
                             EGL_OPENGL_ES2_BIT, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8,
                             EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8, EGL_NONE};
    EGLConfig config{};
    EGLint count = 0;
    if (!eglChooseConfig(display, format, &config, 1, &count) || count != 1 ||
        !eglBindAPI(EGL_OPENGL_ES_API)) return 22;
    const EGLint size[] = {EGL_WIDTH, kWidth, EGL_HEIGHT, kHeight, EGL_NONE};
    EGLSurface surface = eglCreatePbufferSurface(display, config, size);
    if (surface == EGL_NO_SURFACE) return 23;
    const EGLint version[] = {EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE};
    EGLContext context = eglCreateContext(display, config, EGL_NO_CONTEXT, version);
    if (context == EGL_NO_CONTEXT || !eglMakeCurrent(display, surface, surface, context)) return 24;
    if (int result = glTest()) return result;
    if (!eglMakeCurrent(display, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT) ||
        !eglDestroyContext(display, context) || !eglDestroySurface(display, surface) ||
        !eglTerminate(display) || !eglReleaseThread() || eglGetError() != EGL_SUCCESS) return 25;
    return 0;
}

int checkComposer() {
    using namespace android;
    auto sm = interface_cast<os::IServiceManager>(ProcessState::self()->getContextObject(nullptr));
    if (!sm) return 40;
    const char* names[] = {"SurfaceFlinger", "SurfaceFlingerAIDL"};
    const char16_t* descriptors[] = {u"android.ui.ISurfaceComposer", u"android.gui.ISurfaceComposer"};
    for (int i = 0; i < 2; ++i) {
        os::Service result;
        if (!sm->checkService2(names[i], &result).isOk() ||
            result.getTag() != os::Service::Tag::serviceWithMetadata) return 41;
        auto target = result.get<os::Service::Tag::serviceWithMetadata>().service;
        if (!target || target->pingBinder() != OK ||
            target->getInterfaceDescriptor() != String16(descriptors[i])) return 42;
        fprintf(stderr, "%s ping and descriptor OK\n", names[i]);
    }
    return 0;
}
}  // namespace

int main(int argc, char** argv) {
    using android::base::GetProperty;
    static_assert(sizeof(void*) == 8);
    if (argc != 2 || getuid() != 1000 || getgid() != 1000 || access("/.dockerenv", F_OK) ||
        !access("/dev/kvm", F_OK) || !expectedDrm() || !access("/dev/fb0", F_OK) ||
        !access("/dev/graphics", F_OK) || GetProperty("ro.product.name", "") != "cloudmobile_x86_64" ||
        GetProperty("ro.build.type", "") != "userdebug" ||
        GetProperty("ro.hardware.egl", "") != "angle" ||
        GetProperty("ro.hardware.vulkan", "") != "pastel") return 2;
    alarm(25);
    const std::string_view mode(argv[1]);
    const auto boot = GetProperty("sys.boot_completed", "");
    if (mode == "composer-after-boot") {
        // Read-only ping and descriptors for the blank NAS fixture. Never draw after boot.
        if (boot != "1" || GetProperty("dev.bootcomplete", "") != "1" ||
            GetProperty("ro.cm17.offline_system_server", "") != "1" ||
            GetProperty("ro.cm17.blank_ce", "") != "1" ||
            GetProperty("init.svc.bootanim", "") != "stopped" ||
            GetProperty("service.bootanim.exit", "") != "1" ||
            getenv("CM17_VKMS_NODE") != nullptr) return 2;
        return checkComposer();
    }
    if (!boot.empty()) return 2;
    if (mode == "composer") return checkComposer();
    if (mode != "draw") return 2;
    fprintf(stderr, "probe pid=%d\n", getpid());
    const int result = render();
    if (result > 20) fprintf(stderr, "render status=%d EGL error=0x%x\n", result, eglGetError());
    return result;
}
