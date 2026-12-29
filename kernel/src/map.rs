//! One pass over base-sorted Limine entries; no physical memory is touched.
#[repr(C)]
#[derive(Clone, Copy)]
pub struct Entry {
    pub base: u64,
    pub length: u64,
    pub kind: u64,
}

pub const MAX_ENTRIES: usize = 4096;

pub fn valid(count: usize, mut read: impl FnMut(usize) -> Option<Entry>) -> bool {
    if !(1..=MAX_ENTRIES).contains(&count) {
        return false;
    }
    let mut previous_base = 0;
    let mut max_end = 0;
    let mut protected_end = 0;
    let mut usable = false;
    for i in 0..count {
        let Some(Entry { base, length, kind }) = read(i) else {
            return false;
        };
        let Some(end) = base.checked_add(length) else {
            return false;
        };
        if length == 0 || base < previous_base || base < protected_end {
            return false;
        }
        // Only usable (0) and bootloader reclaimable (5) are guaranteed
        // page aligned and disjoint from *every* other range. The latter
        // is not free: the bootloader's page tables are still active.
        if kind == 0 || kind == 5 {
            if (base | length) & 4095 != 0 || base < max_end {
                return false;
            }
            protected_end = end;
            usable |= kind == 0;
        }
        previous_base = base;
        max_end = max_end.max(end);
    }
    usable
}

#[cfg(test)]
mod tests {
    use super::*;
    fn check(rows: &[(u64, u64, u64)]) -> bool {
        valid(rows.len(), |i| {
            let (base, length, kind) = rows[i];
            Some(Entry { base, length, kind })
        })
    }

    #[test]
    fn only_usable_counts() {
        assert!(!check(&[(0, 4096, 5), (4096, 4096, 6), (8192, 1, 100)]));
        assert!(check(&[(0, 4096, 5), (4096, 4096, 0)]));
    }

    #[test]
    fn reserved_ranges_can_overlap_each_other_but_not_usable() {
        assert!(check(&[(1, 4000, 1), (100, 8, 8), (4096, 4096, 0)]));
        assert!(!check(&[(1, 5000, 1), (100, 8, 8), (4096, 4096, 0)]));
        assert!(!check(&[(0, 4096, 0), (4000, 96, 7)]));
        assert!(!check(&[(0, 4096, 0), (0, 4096, 0)]));
    }

    #[test]
    fn reject_invalid_ranges() {
        assert!(!check(&[(1, 4096, 0)]));
        assert!(!check(&[(0, 4097, 0)]));
        assert!(!check(&[(0, 4096, 0), (4096, 0, 1)]));
        assert!(!check(&[(0, 4096, 0), (u64::MAX, 1, 1)]));
        assert!(!check(&[(0, 4096, 0), (5000, 1, 1), (4500, 1, 1)]));
    }

    #[test]
    fn reject_before_read_and_handle_missing_entry() {
        assert!(!valid(0, |_| unreachable!()));
        assert!(!valid(MAX_ENTRIES + 1, |_| unreachable!()));
        assert!(!valid(1, |_| None));
    }
}
