"""Only test host packaging checks; no executable or VM is launched."""
import struct
import unittest

import build_m0 as b


class ElfChecks(unittest.TestCase):
    def setUp(self):
        image = self.image = bytearray(4096)
        image[:7] = b"\x7fELF\x02\x01\x01"
        base = 0xffffffff80000000
        struct.pack_into("<HHIQQ", image, 16, 2, 62, 1, base + 4096, 64)
        struct.pack_into("<HH", image, 54, 56, 4)
        for i, flags in enumerate((6, 5, 4, 6)):
            struct.pack_into("<IIQQQQQQ", image, 64 + i * 56, 1, flags, 0,
                             base + i * 4096, 0, 256, 4096, 4096)

    def test_static_entry(self):
        self.assertEqual(b.check_elf(self.image), "0xffffffff80001000")

    def test_wrong_entry_wx_overlap_or_bad_table(self):
        for offset, value in ((24, 0), (68, 7), (124, 7), (120, 3), (96, 5000),
                              (104, 4097), (32, 4096)):
            data = self.image.copy()
            struct.pack_into("<I", data, offset, value)
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                b.check_elf(data)

    def test_short_file(self):
        for size in (0, 32, 64, 280):
            with self.assertRaises(ValueError):
                b.check_elf(self.image[:size])
