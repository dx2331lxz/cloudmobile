// Google APIs x86_64 36 r07 libndk_translation_proxy_libEGL.so only.
// The driver already returned a non-null address in r15. Keep that address
// and r14 (the original name) for Berberis's MakeTrampolineCallable.
// Only the calling convention is shared with glBindAttribLocation.

.section .extension_name,"a"
extension_name:
    .asciz "glBindUniformLocationCHROMIUM"

.section .lookup,"ax"
.Lentry:
    call check_name
    test %eax, %eax
    je .Lentry + 0x39  // use_adapter, at 0x386b9
    lea table(%rip), %r13
    // Fall through to the original table search with r12d = 8.

.section .check,"ax"
check_name:
    push %rbp
    mov %r14, %rdi
    lea extension_name(%rip), %rsi
    call strcmp_plt
    pop %rbp
    mov $8, %r12d
    lea adapter(%rip), %rdx
    ret
