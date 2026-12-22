"""Verify the sonic-rest-api runtime payload and matching detached debug symbols."""

import re
import struct
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zlib
from pathlib import Path

RUNTIME, DEBUG, READELF, OBJCOPY = [Path(p).absolute() for p in sys.argv[1:5]]
del sys.argv[1:5]


def tar_entries(archive):
    with tarfile.open(archive) as tar:
        result = {}
        for member in tar:
            if member.isdir():
                continue
            name = member.name.removeprefix("./")
            if name in result or not member.isfile():
                raise AssertionError(f"Unexpected duplicate or non-file entry: {name}")
            result[name] = (member, tar.extractfile(member).read())
        return result


def readelf(*args):
    return subprocess.check_output([str(READELF), *map(str, args)], text=True)


class RestApiInstallContractTest(unittest.TestCase):
    def test_runtime_binary_and_debug_symbols(self):
        runtime = tar_entries(RUNTIME)
        debug = tar_entries(DEBUG)

        self.assertEqual(set(runtime), {"usr/sbin/go-server-server"})
        member, data = runtime["usr/sbin/go-server-server"]
        self.assertEqual((member.uid, member.gid, member.mode), (0, 0, 0o755))
        self.assertTrue(data.startswith(b"\x7fELF"))

        with tempfile.TemporaryDirectory(prefix="restapi-elf-") as tmp:
            root = Path(tmp)
            binary = root / "go-server-server"
            binary.write_bytes(data)

            self.assertIn("Advanced Micro Devices X86-64", readelf("-h", binary))

            match = re.search(r"Build ID: ([0-9a-f]+)", readelf("-n", binary))
            self.assertIsNotNone(match, "Expected GNU Build ID note in go-server-server")
            build_id = match.group(1)

            debug_path = f"usr/lib/debug/.build-id/{build_id[:2]}/{build_id[2:]}.debug"
            self.assertEqual(set(debug), {debug_path})

            debug_member, debug_data = debug[debug_path]
            self.assertEqual((debug_member.uid, debug_member.gid, debug_member.mode), (0, 0, 0o644))
            symbols = root / Path(debug_path).name
            symbols.write_bytes(debug_data)

            debug_match = re.search(r"Build ID: ([0-9a-f]+)", readelf("-n", symbols))
            self.assertIsNotNone(debug_match)
            self.assertEqual(debug_match.group(1), build_id)

            self.assertIn(".debug_info", readelf("-SW", symbols))
            self.assertIn(".debug_line", readelf("-SW", symbols))
            self.assertNotRegex(readelf("-SW", binary), r"\.(?:z?debug_)\w+")

            dynamic = readelf("-d", binary)
            self.assertIn("libswsscommon.so.0", dynamic)
            self.assertNotIn("_solib", dynamic)
            self.assertNotIn(".runfiles", dynamic)
            self.assertNotRegex(dynamic, r"\((?:RPATH|RUNPATH)\)")

            link = root / "debuglink"
            subprocess.run([str(OBJCOPY), "--dump-section", f".gnu_debuglink={link}", str(binary)], check=True)
            payload = link.read_bytes()
            end = payload.index(b"\0")
            self.assertEqual(payload[:end].decode(), symbols.name)
            expected_crc = struct.unpack_from("<I", payload, (end + 4) & ~3)[0]
            self.assertEqual(expected_crc, zlib.crc32(debug_data))


if __name__ == "__main__":
    unittest.main()
