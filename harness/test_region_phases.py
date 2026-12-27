from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from region_phases import verify_phases


class RegionPhases(unittest.TestCase):
    def test_order_and_lifecycle(self):
        with TemporaryDirectory() as d:
            p = Path(d) / 'raw'
            raw = bytes(range(251)) * 100
            p.write_bytes(raw)
            calls = []

            @contextmanager
            def open_reader():
                reads = []
                calls.append(reads)
                yield reads

            def read(reader, offset, length):
                reader.append((offset, length))
                return raw[offset:offset + length]

            result = verify_phases(p, open_reader, read)
            trace = result['trace']
            self.assertEqual(calls[:-1], [[point] for point in trace])
            self.assertEqual(calls[-1], trace + trace)
            self.assertEqual(result['first_checks'], result['repeat_checks'])
            self.assertFalse(result['timings_collected'])

    def test_wrong_repeat_rejected(self):
        with TemporaryDirectory() as d:
            p = Path(d) / 'raw'
            p.write_bytes(b'x')

            @contextmanager
            def open_reader():
                yield iter([b'x', b'y'])

            with self.assertRaisesRegex(ValueError, 'region mismatch'):
                verify_phases(p, open_reader, lambda reader, *_: next(reader))


if __name__ == '__main__':
    unittest.main()
