// Host test of the exact dispatch and eligibility code compiled into the r2 copy.
#include <cassert>
#include <cstdint>
#include <cstring>
#include <type_traits>

struct JNIEnv {
    int errors = 0;
};

struct JNINativeMethod {
    const char* name;
    const char* signature;
    void* fnPtr;
};

static int jniThrowException(JNIEnv* env, const char* type, const char* message) {
    assert(std::strcmp(type, "java/io/IOException") == 0);
    assert(std::strcmp(message, "CLAT unavailable in offline container") == 0);
    ++env->errors;
    return 0;
}

#include "clat_offline.h"

template <typename R, typename... Args> static void check(JNIEnv* env, Args... args) {
    auto original = +[](JNIEnv*, Args...) -> R { std::abort(); };
    JNINativeMethod input = {"example", "test", reinterpret_cast<void*>(original)};
    const auto denied = cm17::deny(input, original);
    assert(input.name == denied.name && input.signature == denied.signature);
    assert(input.fnPtr != denied.fnPtr);
    auto fn = reinterpret_cast<decltype(original)>(denied.fnPtr);
    const int count = env->errors;
    if constexpr (std::is_void_v<R>) {
        fn(env, args...);
    } else if constexpr (std::is_pointer_v<R>) {
        assert(fn(env, args...) == nullptr);
    } else {
        assert(fn(env, args...) == -1);
    }
    assert(env->errors == count + 1);
}

int main() {
    for (unsigned mask = 0; mask < 64; ++mask) {
        const bool offline =
            cm17::eligible(mask & 1 ? 1000 : 0, mask & 2 ? 1000 : 9999, mask & 4,
                           mask & 8 ? "1" : "0", mask & 16 ? "1" : "", mask & 32 ? "" : "1");
        assert(offline == (mask == 63));
        assert(cm17::mustAbort(true, offline) == !offline);
        assert(!cm17::mustAbort(false, offline));
    }
    assert(!cm17::eligible(1000, 1000, true, "1", "1", "0"));
    assert(!cm17::eligible(1000, 1000, true, "1", "10", ""));
    JNIEnv env;
    void* obj = nullptr;
    check<void*>(&env, obj, obj, 0);
    check<void*>(&env, obj, obj, obj, obj, 0);
    check<int>(&env, obj, obj);
    check<int>(&env, obj, obj, 0, 0);
    check<int>(&env, obj);
    check<int>(&env, obj, 0);
    check<void>(&env, obj, obj, obj, 0);
    check<void>(&env, obj, obj, obj, 0);
    check<int>(&env, obj, obj, obj, obj, obj, obj, obj, obj);
    check<void>(&env, obj, 0);
    check<int64_t>(&env, obj, obj);
    assert(env.errors == 11);
}
