import copy
import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile


MODULE = Path(__file__).resolve().parents[2] / "scripts/build/package-release.py"
SPEC = importlib.util.spec_from_file_location("package_release", MODULE)
release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release)


class PublishReleaseTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        self.releases = root / "releases"
        self.stage = root / "sd"
        self.entry = "3ds/cvstodia3ds/boot.3dsx"
        executable = self.stage / self.entry
        executable.parent.mkdir(parents=True)
        executable.write_bytes(struct.pack("<4sHH6I", b"3DSX", 32, 4, 0, 0, 1, 0, 0, 0) + bytes(13))
        self.receipt = {
            "schema": 1,
            "milestone": "TEST",
            "build": 1,
            "scope": "Local packager verification",
            "entrypoint": self.entry,
            "files": {self.entry: release.digest(executable)},
            "commits": dict.fromkeys(("main", "engine", "research"), "a" * 40),
            "versions": {"devkitARM": "test"},
            "validation": {
                "build": {"status": "passed", "evidence": "test"},
                "azahar": {"status": "passed", "evidence": "test"},
                "hardware": {"status": "pending", "evidence": "test"},
            },
        }

    def publish(self, receipt, changelog=b"# Build\n"):
        return release.publish(self.releases, self.stage, receipt, changelog)

    def test_reproducible_sd_zip_and_immutable_history(self):
        latest, manifest = self.publish(self.receipt)
        with ZipFile(latest / release.ZIP_NAME) as archive:
            self.assertEqual(archive.namelist(), [self.entry])
            self.assertIsNone(archive.testzip())
        self.assertEqual(self.publish(self.receipt)[1], manifest)
        self.assertEqual(release.verify_release(self.releases / "history/test-build-000001"), manifest)
        with self.assertRaisesRegex(ValueError, "already used"):
            self.publish(self.receipt, b"# Changed\n")
        self.assertEqual(release.verify_release(latest), manifest)

    def test_failed_checks_or_incomplete_payload_keep_latest(self):
        latest, manifest = self.publish(self.receipt)
        second = copy.deepcopy(self.receipt)
        second["build"] = 2
        second["validation"]["azahar"]["status"] = "failed"
        with self.assertRaisesRegex(ValueError, "azahar"):
            self.publish(second)
        second["validation"]["azahar"]["status"] = "passed"
        second["files"]["3ds/cvstodia3ds/room.bin"] = "f" * 64
        with self.assertRaisesRegex(ValueError, "Missing"):
            self.publish(second)
        self.assertEqual(release.verify_release(latest), manifest)

    def test_failed_latest_swap_rolls_back_and_can_retry(self):
        latest, first = self.publish(self.receipt)
        second = dict(self.receipt, build=2)
        rename = Path.rename

        def fail_latest_swap(source, destination):
            if source.name == "candidate" and destination == latest:
                raise OSError("simulated destination lock")
            return rename(source, destination)

        with patch.object(Path, "rename", fail_latest_swap):
            with self.assertRaisesRegex(OSError, "destination lock"):
                self.publish(second)
        self.assertEqual(release.verify_release(latest), first)
        self.assertEqual(self.publish(second)[1]["build"], 2)


if __name__ == "__main__":
    unittest.main()
