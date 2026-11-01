"""Boundary checks and independent byte oracle for synthetic opaque rows."""
from dataclasses import replace
import struct
import unittest

from row_memory import GuardedBytes, MemoryContractError, RowPlane, RowView, copy_planes


class MemoryBoundaryTests(unittest.TestCase):
    def make_planes(self):
        return [RowPlane(i, 0x1000 + i * 0x1000, 8, 32) for i in range(3)]

    def views(self, planes):
        return [RowView(p.buffer.base + p.stride * 2, 3, p.stride, p.stride) for p in planes]

    def test_exact_last_byte_allowed_and_real_guard_storage_unaddressable(self):
        b = GuardedBytes(0x1000, 16)
        b.write(0x100F, b'Z')
        self.assertEqual(b.read(0x100F, 1), b'Z')
        for address, count in ((0x0FFF, 1), (0x1010, 1), (0x100F, 2)):
            with self.subTest(address=address), self.assertRaisesRegex(MemoryContractError, 'buffer_boundary'):
                b.read(address, count)
        self.assertEqual(b.reads, 1)
        self.assertTrue(b.guards_ok())

    def test_u32_allocation_and_access_wrap_refused(self):
        with self.assertRaisesRegex(MemoryContractError, 'u32_extent_wrap'):
            GuardedBytes(0xFFFFFFF0, 32)
        b = GuardedBytes(0xFFFFFFE0, 32)
        self.assertEqual(len(b.read(0xFFFFFFFF, 1)), 1)
        with self.assertRaisesRegex(MemoryContractError, 'u32_access_wrap'):
            b.read(0xFFFFFFFF, 2)

    def test_bad_third_plane_refuses_before_first_plane_read(self):
        planes = self.make_planes(); views = self.views(planes)
        views[2] = replace(views[2], pointer=planes[1].buffer.base)
        with self.assertRaisesRegex(MemoryContractError, 'pointer_not_source_row_origin'):
            copy_planes(planes, views)
        self.assertEqual([p.buffer.reads for p in planes], [0, 0, 0])

    def test_guard_and_body_corruption_are_detected_before_reading(self):
        for offset in (0, -1, 64 + 19):
            planes = self.make_planes(); views = self.views(planes)
            planes[2].buffer._data[offset] ^= 1
            with self.subTest(offset=offset), self.assertRaisesRegex(MemoryContractError, 'source_integrity_failed'):
                copy_planes(planes, views)
            self.assertEqual(sum(p.buffer.reads for p in planes), 0)

    def test_copy_has_actual_unique_rows_and_does_not_alias_sources(self):
        planes = self.make_planes(); copies = copy_planes(planes, self.views(planes))
        for index, result in enumerate(copies):
            self.assertEqual(len(result.data), 96)
            self.assertEqual(result.source_reads, 3)
            self.assertEqual(result.source_bytes_read, 96)
            for row in range(3):
                data = result.data[row * 32:(row + 1) * 32]
                self.assertEqual(struct.unpack('<4sIII', data[:16]), (b'ROW1', index, row + 2, 32))
                self.assertEqual(list(data[16:]), [(31 * index + 7 * (row + 2) + 11 * col) % 256 for col in range(16)])
            planes[index].buffer.write(planes[index].buffer.base + 2 * 32, b'X')
            self.assertEqual(result.data[0], ord('R'))
            self.assertTrue(result.destination_guards_ok)

    def test_small_payload_skips_padding_without_reading_extra_bytes(self):
        planes = self.make_planes(); views = [replace(v, row_bytes=20) for v in self.views(planes)]
        result = copy_planes(planes, views)
        self.assertEqual([len(r.data) for r in result], [60, 60, 60])
        self.assertEqual([r.source_bytes_read for r in result], [60, 60, 60])
        self.assertTrue(all(p.intact() for p in planes))

    def test_crop_interval_does_not_include_prior_inspection_reads(self):
        planes = self.make_planes()
        for plane in planes:
            plane.buffer.read(plane.buffer.base, 1)
        copies = copy_planes(planes, self.views(planes))
        for plane, result in zip(planes, copies):
            self.assertEqual(result.source_reads, 3)
            self.assertEqual(result.source_read_start, plane.buffer.base + 64)
            self.assertEqual(result.source_read_end, plane.buffer.base + 160)

    def test_integrity_hash_scans_are_counted_separately_from_crop_reads(self):
        b = GuardedBytes(0x1000, 32)
        b.digest()
        self.assertEqual((b.hash_scans, b.hash_bytes, b.reads, b.bytes_read), (1, 32, 0, 0))
        b.read(0x1000, 2)
        self.assertEqual((b.hash_scans, b.hash_bytes, b.reads, b.bytes_read), (1, 32, 1, 2))

    def test_width_stride_height_budget_and_pointer_fail_before_reads(self):
        for mutation, code in (
            ({'row_bytes': 33}, 'row_bytes_exceed_stride'),
            ({'stride': 31}, 'stride_contract_mismatch'),
            ({'rows': 7}, 'view_outside_source'),
            ({'pointer': 0x1041}, 'pointer_not_source_row_origin'),
            ({'pointer': 0xFFFFFFF0}, 'u32_view_wrap'),
            ({'rows': 0}, 'invalid_view_rows')):
            planes = self.make_planes(); views = self.views(planes)
            views[0] = replace(views[0], **mutation)
            with self.subTest(code=code), self.assertRaisesRegex(MemoryContractError, code):
                copy_planes(planes, views)
            self.assertEqual(sum(p.buffer.reads for p in planes), 0)
        planes = self.make_planes()
        with self.assertRaisesRegex(MemoryContractError, 'output_budget_exceeded'):
            copy_planes(planes, self.views(planes), output_limit=287)
        self.assertEqual(sum(p.buffer.reads for p in planes), 0)

    def test_invalid_types_and_resource_capacity_rejected_without_allocation(self):
        for base, size in ((True, 1), (0, True), (0, 0), (0, 40 * 1024 * 1024 + 1), (-1, 1)):
            with self.subTest(base=base, size=size), self.assertRaises(MemoryContractError):
                GuardedBytes(base, size)


if __name__ == "__main__":
    unittest.main()
