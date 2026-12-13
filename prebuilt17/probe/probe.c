// JNI static method with two jint arguments. Neither reference is dereferenced.
__attribute__((visibility("default")))
int Java_dev_cloudmobile_probe_ProbeActivity_multiply(void *env, void *cls, int a, int b) {
    (void)env;
    (void)cls;
    return a * b;
}
