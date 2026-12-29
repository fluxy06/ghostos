//! Wire constants and integer layouts from the pinned Limine protocol, base 6.
//! Requests are one contiguous, writable, 8-byte aligned block; no crate or C ABI shim.
use crate::map::{self, Entry};
use core::ptr::read_volatile;

#[repr(C)]
struct Request {
    id: [u64; 4],
    revision: u64,
    response: u64,
}

impl Request {
    const fn new(a: u64, b: u64) -> Self {
        Self {
            id: [0xc7b1dd30df4c8b88, 0x0a82e883a194f07b, a, b],
            revision: 0,
            response: 0,
        }
    }
}

#[repr(C)]
struct Requests {
    start: [u64; 4],
    base: [u64; 3],
    firmware: Request,
    map: Request,
    end: [u64; 2],
}

#[used]
#[unsafe(link_section = ".limine_requests")]
static mut REQUESTS: Requests = Requests {
    start: [0xf6b8f4b39de7d1ae, 0xfab91a6940fcb9cf, 0x785c6ed015d3e316, 0x181e920a7852b9d9],
    base: [0xf9562b2d5c95a6c8, 0x6a7b384944536bdc, 6],
    firmware: Request::new(0x8c2f75d90bef28a8, 0x7045a4688eac00c3),
    map: Request::new(0x67cf3d9d378a806f, 0xe304acdfc50c3c62),
    end: [0xadc0e0531bb10d03, 0x9572709f31764c62],
};

fn valid_region(addr: u64, bytes: u64) -> bool {
    addr >= 0xffff_8000_0000_0000 && addr & 7 == 0 && addr.checked_add(bytes).is_some()
}

// The pinned loader must supply live, readable HHDM objects. Canonical addresses
// and arithmetic bounds alone cannot establish that the pages are mapped.
unsafe fn words<const N: usize>(addr: u64) -> Option<[u64; N]> {
    if !valid_region(addr, size_of::<[u64; N]>() as u64) {
        return None;
    }
    // SAFETY: caller provides the mapping; every bit pattern of the integer array is valid.
    Some(unsafe { read_volatile(addr as *const [u64; N]) })
}

/// Requires completed Limine handoff and unchanged loader mappings on the BSP.
pub unsafe fn check() -> Result<(), &'static [u8]> {
    // SAFETY: the bootloader has stopped writing the requests; no APs were started.
    let (base, firmware, response) = unsafe {
        (read_volatile(&raw const REQUESTS.base),
         read_volatile(&raw const REQUESTS.firmware.response),
         read_volatile(&raw const REQUESTS.map.response))
    };
    if base[1] != 6 || base[2] != 0 {
        return Err(b"revision");
    }
    // SAFETY: the pinned loader owns all response pages until reclamation.
    if !matches!(unsafe { words(firmware) }, Some([_, 2])) {
        return Err(b"uefi64");
    }
    let Some([_, count, entries]) = (unsafe { words(response) }) else {
        return Err(b"response");
    };
    if !(1..=map::MAX_ENTRIES as u64).contains(&count) || !valid_region(entries, count * 8) {
        return Err(b"entries");
    }
    // The feature corrupts the first entry locally, never the loader's map.
    let valid = map::valid(count as usize, |i| {
        // SAFETY: count and array span checked above; the HHDM contract also
        // covers the individual entries. No foreign Rust references are formed.
        let [ptr] = unsafe { words(entries + i as u64 * 8) }?;
        let [base, mut length, kind] = unsafe { words(ptr) }?;
        if cfg!(feature = "bad-map-test") && i == 0 {
            length = 0;
        }
        Some(Entry { base, length, kind })
    });
    if !valid {
        return Err(b"map");
    }
    Ok(())
}
