#pragma once

// Include after JNIHelp.h. The gate and dispatch are also tested against a fake host JNI.
#include <cstdlib>
#include <string_view>
#include <type_traits>

namespace cm17 {

inline bool eligible(unsigned uid, unsigned gid, bool container, std::string_view debuggable,
                     std::string_view offline, std::string_view bpf) {
    return uid == 1000 && gid == 1000 && container && debuggable == "1" && offline == "1" &&
           bpf.empty();
}

inline bool mustAbort(bool fatal, bool offline) { return fatal && !offline; }

// Derive each stub's ABI from the corresponding r2 native function. Do not pass
// through any arguments, including file descriptors and PIDs, to the original.
template <typename R, typename... Args>
JNINativeMethod deny(JNINativeMethod method, R (*original)(JNIEnv*, Args...)) {
    if (method.fnPtr != reinterpret_cast<void*>(original))
        std::abort();
    auto reject = +[](JNIEnv* env, Args...) -> R {
        jniThrowException(env, "java/io/IOException", "CLAT unavailable in offline container");
        if constexpr (std::is_pointer_v<R>) {
            return nullptr;
        } else if constexpr (!std::is_void_v<R>) {
            return -1;
        }
    };
    method.fnPtr = reinterpret_cast<void*>(reject);
    return method;
}

} // namespace cm17
