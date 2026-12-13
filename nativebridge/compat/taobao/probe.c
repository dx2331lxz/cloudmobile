// Freestanding Android GLES 3 probe. Link against the tested system libraries.
extern void *eglGetDisplay(void *);
extern unsigned eglInitialize(void *, int *, int *);
extern unsigned eglChooseConfig(void *, const int *, void **, int, int *);
extern void *eglCreatePbufferSurface(void *, void *, const int *);
extern void *eglCreateContext(void *, void *, void *, const int *);
extern unsigned eglMakeCurrent(void *, void *, void *, void *);
extern int eglGetError(void);
extern const char *glGetString(unsigned);
extern const char *glGetStringi(unsigned, unsigned);
extern void glGetIntegerv(unsigned, int *);
extern void *eglGetProcAddress(const char *);
extern void _exit(int);
extern int dprintf(int, const char *, ...);
extern char *strstr(const char *, const char *);
#define check(cmd)                                                                                 \
    if (!(cmd)) {                                                                                  \
        dprintf(1, "failed: %s %x\n", #cmd, eglGetError());                                        \
        _exit(1);                                                                                  \
    }
#if __x86_64__
__asm__(".global _start\n_start: and $-16,%rsp; call run");
#else
__asm__(".global _start\n_start: bl run");
#endif
extern unsigned glCreateShader(unsigned);
extern void glShaderSource(unsigned, int, const char **, const int *);
extern void glCompileShader(unsigned);
extern unsigned glCreateProgram(void);
extern void glAttachShader(unsigned, unsigned);
extern void glLinkProgram(unsigned);
extern void glGetProgramiv(unsigned, unsigned, int *);
extern int glGetUniformLocation(unsigned, const char *);
extern void glUniform4f(int, float, float, float, float);
extern void glUseProgram(unsigned);
extern void glDrawArrays(unsigned, int, int);
extern void glReadPixels(int, int, int, int, unsigned, unsigned, void *);
extern unsigned glGetError(void);
extern void glViewport(int, int, int, int);
static void render(void *ptr) {
    // Bind a real uniform before linking and draw a magenta triangle.
    unsigned p = glCreateProgram();
    const char *src[] = {"#version 300 es\nvoid main(){vec2 "
                         "pos[3]=vec2[3](vec2(-1,-1),vec2(3,-1),vec2(-1,3));gl_Position=vec4(pos["
                         "gl_VertexID],0,1);}",
                         "#version 300 es\nprecision mediump float;uniform vec4 color;out vec4 "
                         "frag;void main(){frag=color;}"};
    for (int i = 0; i < 2; i++) {
        unsigned id = glCreateShader(i == 0 ? 0x8B31 : 0x8B30);
        glShaderSource(id, 1, &src[i], 0);
        glCompileShader(id);
        glAttachShader(p, id);
    }
    ((void (*)(unsigned, int, const char *))ptr)(p, 7, "color");
    glLinkProgram(p);
    int ok = 0;
    glGetProgramiv(p, 0x8B82, &ok);
    int loc = glGetUniformLocation(p, "color");
    glUseProgram(p);
    glUniform4f(7, 1.0, 0.0, 1.0, 1.0);
    glViewport(0, 0, 16, 16);
    glDrawArrays(4, 0, 3);
    unsigned char pixel[4] = {0};
    glReadPixels(5, 5, 1, 1, 0x1908, 0x1401, pixel);
    unsigned err = glGetError();
    dprintf(1, "link=%d location=%d pixel=%d,%d,%d,%d error=0x%x\n", ok, loc, pixel[0], pixel[1],
            pixel[2], pixel[3], err);
    if (!ok || loc != 7 || pixel[0] != 255 || pixel[1] != 0 || pixel[2] != 255 || pixel[3] != 255 ||
        err)
        _exit(3);
}

void run(void) {
    void *d = eglGetDisplay(0);
    check(d);
    check(eglInitialize(d, 0, 0));
    // EGL_SURFACE_TYPE, EGL_PBUFFER_BIT, EGL_RENDERABLE_TYPE, EGL_OPENGL_ES2_BIT.
    int attrs[] = {0x3033, 1, 0x3040, 4, 0x3038}, ns = 0;
    void *config = 0;
    check(eglChooseConfig(d, attrs, &config, 1, &ns) && ns);
    int ctxattrs[] = {0x3098, 3, 0x3038}, dims[] = {0x3057, 16, 0x3056, 16, 0x3038};
    void *ctx = eglCreateContext(d, config, 0, ctxattrs);
    check(ctx);
    void *s = eglCreatePbufferSurface(d, config, dims);
    check(s);
    check(eglMakeCurrent(d, s, s, ctx));
    const char *ext = "GL_CHROMIUM_bind_uniform_location";
    int n = 0;
    glGetIntegerv(0x821d, &n);
    int idx = -1;
    for (int i = 0; i < n; i++) {
        const char *entry = glGetStringi(0x1f03, i);
        if (entry && strstr(entry, ext))
            idx = i;
    }
    const char *all = glGetString(0x1f03);
    void *func = eglGetProcAddress("glBindUniformLocationCHROMIUM");
    dprintf(1, "renderer=%s\nversion=%s\nextension=%d index=%d n=%d proc=%p\n", glGetString(0x1f01),
            glGetString(0x1f02), all && !!strstr(all, ext), idx, n, func);
    if (!func || idx < 0)
        _exit(2);
    // Exercise the normal lookup and an unsupported name as well.
    if (!eglGetProcAddress("glBindAttribLocation") || eglGetProcAddress("glNotAnEntryPoint_CMTEST"))
        _exit(4);
    render(func);
    _exit(0);
}
