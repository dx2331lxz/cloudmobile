SECTIONS {
    .update 0x86c08 : {
        *(.text.update)
        *(.text.transform)
    }
    ASSERT(. <= 0x86ed8, "SHA256 update/transform exceed verified range")
    .final 0x86ed8 : {
        *(.text.final)
        *(.rodata*)
    }
    ASSERT(. <= 0x87424, "SHA256 final/constants exceed verified range")
    .eh_frame : { *(.eh_frame*) }
    /DISCARD/ : { *(.comment) *(.note*) }
}
