#![no_std]
#![no_main]

mod handoff;
mod map;

use core::arch::{asm, global_asm};
use core::panic::PanicInfo;

// The entry point is not called by Rust. Switch to our own aligned stack
// without using the loader stack. Preserve the incoming flags before checking
// the base-6 System V handoff. No IDT or FP/SIMD state is required or used.
global_asm!(
    r#"
    .section .text.entry,"ax"
    .global _start
    .type _start,@function
_start:
    mov rdx, rsp
    lea rsp, [rip + __stack_top]
    pushfq
    pop rcx
    cli
    cld
    mov edi, 1
    test ecx, 0x600
    jnz 2f
    mov ax, cs
    cmp ax, 0x28
    jne 2f
    mov ax, ss
    cmp ax, 0x30
    jne 2f
    mov rax, cr0
    and eax, 0x80010001
    cmp eax, 0x80010001
    jne 2f
    mov rax, cr4
    and eax, 0x1020
    cmp eax, 0x20
    jne 2f
    mov rax, rdx
    shr rax, 47
    cmp eax, 0x1ffff
    jne 2f
    and edx, 15
    cmp edx, 8
    jne 2f
    xor edi, edi
2:
    call {rust_entry}
    ud2
    .size _start, .-_start
"#,
    rust_entry = sym entry,
);

const fn identity(text: &str, len: usize) -> bool {
    let bytes = text.as_bytes();
    if bytes.len() != len {
        return false;
    }
    let mut nonzero = false;
    let mut i = 0;
    while i < len {
        let c = bytes[i];
        if !(c.is_ascii_digit() || (c >= b'a' && c <= b'f')) {
            return false;
        }
        nonzero |= c != b'0';
        i += 1;
    }
    nonzero
}

const _: () = {
    assert!(identity(env!("GHOSTOS_COMMIT"), 40));
    assert!(identity(env!("GHOSTOS_BUILD_ID"), 64));
    assert!(cfg!(feature = "panic-test") as u8 + cfg!(feature = "bad-map-test") as u8
        + cfg!(feature = "silent-test") as u8 + cfg!(feature = "hang-test") as u8 <= 1);
};

const COM1: u16 = 0x3f8;
const MARKER: &str = concat!("BOOT_OK ", env!("GHOSTOS_COMMIT"), " ", env!("GHOSTOS_BUILD_ID"), "\n");

fn uart_out(offset: u16, value: u8) {
    // SAFETY: M0 is restricted to QEMU at CPL0 with a dedicated 16550 on COM1.
    unsafe { asm!("out dx, al", in("dx") COM1 + offset, in("al") value, options(nostack)) }
}

fn init_uart() {
    uart_out(3, 3);    // Clear DLAB before disabling UART interrupts.
    uart_out(1, 0);
    uart_out(3, 0x80);
    uart_out(0, 1);    // 115200 baud
    uart_out(1, 0);
    uart_out(3, 3);    // 8N1
    uart_out(2, 7);
    uart_out(4, 3);
}

fn wait_uart(mask: u8) {
    for _ in 0..100_000 {
        let status: u8;
        // SAFETY: read the same dedicated UART's line status register.
        unsafe { asm!("in al, dx", in("dx") COM1 + 5, out("al") status, options(nostack)) }
        if status != 0xff && status & mask != 0 {
            return;
        }
    }
    exit(0x11); // No recursive attempt to report a broken console.
}

fn serial(bytes: &[u8]) {
    for &byte in bytes {
        wait_uart(0x20);
        uart_out(0, byte);
    }
    wait_uart(0x40); // Wait for the shift register, not just the holding register.
}

fn halt() -> ! {
    // SAFETY: interrupts stay masked; there is no return path.
    unsafe { asm!("2: hlt", "jmp 2b", options(noreturn, nostack)) }
}

fn exit(code: u32) -> ! {
    // SAFETY: test-only isa-debug-exit in the isolated QEMU profile.
    unsafe { asm!("out dx, eax", in("dx") 0xf4u16, in("eax") code, options(nostack)) }
    halt()
}

fn fail(reason: &[u8]) -> ! {
    serial(b"\nBOOT_FAIL ");
    serial(reason);
    serial(b"\n");
    exit(0x11)
}

#[panic_handler]
fn panic(_: &PanicInfo) -> ! {
    serial(b"\nPANIC rust\n");
    exit(0x11)
}

extern "C" fn entry(failed_precheck: u32) -> ! {
    init_uart();
    if failed_precheck != 0 {
        fail(b"entry");
    }
    // SAFETY: called once on the BSP by Limine, before modifying any mappings.
    if let Err(reason) = unsafe { handoff::check() } {
        fail(reason);
    }
    serial(b"\nLIMINE_BASE 6\n");
    if cfg!(feature = "panic-test") {
        panic!("injected");
    }
    if !cfg!(feature = "silent-test") {
        serial(MARKER.as_bytes());
    }
    if cfg!(feature = "hang-test") {
        halt();
    }
    exit(0x10)
}
