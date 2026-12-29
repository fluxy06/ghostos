OUTPUT_FORMAT(elf64-x86-64)
ENTRY(_start)

PHDRS {
    requests PT_LOAD FLAGS(6);
    text     PT_LOAD FLAGS(5);
    rodata   PT_LOAD FLAGS(4);
    data     PT_LOAD FLAGS(6);
}

SECTIONS {
    . = 0xffffffff80000000;
    .limine_requests : { KEEP(*(.limine_requests)) } :requests
    .text ALIGN(4096) : { KEEP(*(.text.entry)) *(.text .text.*) } :text
    .rodata ALIGN(4096) : { *(.rodata .rodata.*) } :rodata
    /* Keep the final PT_LOAD file offset in bounds even with no globals. */
    .data ALIGN(4096) : { BYTE(0) *(.data .data.*) *(.got .got.*) } :data
    .bss ALIGN(16) (NOLOAD) : {
        *(.bss .bss.* COMMON)
        . = ALIGN(16);
        . += 65536;
        __stack_top = .;
    } :data
    /DISCARD/ : { *(.eh_frame*) *(.note*) *(.comment) }
}
