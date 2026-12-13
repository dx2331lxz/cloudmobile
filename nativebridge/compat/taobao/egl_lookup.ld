/* Addressed within the verified r07 proxy, independent of its load base. */
table = 0x58b20;
strcmp_plt = 0x57f10;
adapter = 0x3aa40;
SECTIONS {
    .extension_name 0x37108 : { *(.extension_name) }
    .lookup 0x38680 : { *(.lookup) }
    .check 0x57fe0 : { *(.check) }
    ASSERT(SIZEOF(.extension_name) == 30, "Unexpected extension name")
    ASSERT(SIZEOF(.lookup) == 16, "Lookup must return to the existing loop")
    ASSERT(SIZEOF(.check) <= 32, "Check exceeds RX padding")
}
