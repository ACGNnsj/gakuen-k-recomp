"""Run the iOS bundle installer with a C++17 compiler (CXX, or c++)."""
from pathlib import Path
import os
import shlex
import subprocess
import sys
import tempfile
import unittest


FRONTEND = Path(__file__).resolve().parents[1] / "third_party/vita3k/vita3k/game-frontend/frontend.cpp"


class BundledFilesystemTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.build.cleanup)
        root = Path(cls.build.name)
        text = FRONTEND.read_text(encoding="utf-8")
        start = text.find("std::string install_bundled_fs(")
        if start < 0:
            raise AssertionError("iOS bundle installer is missing")
        installer = text[start:text.index("\n#endif", start)]
        source = root / "installer.cpp"
        source.write_text("#include <filesystem>\n#include <string>\n#include <iostream>\n#include <thread>\n#include <vector>\n#include <atomic>\n#include <mutex>\n#include <system_error>\n" + installer + r'''
int main(int argc, char **argv) {
    if (argc != 3) return 2;
    const auto error = install_bundled_fs(argv[1], argv[2]);
    if (!error.empty()) std::cerr << error << '\n';
    return error.empty() ? 0 : 1;
}
''', encoding="utf-8")
        cls.executable = root / ("installer.exe" if os.name == "nt" else "installer")
        subprocess.run([*shlex.split(os.environ.get("CXX", "c++")), "-std=c++17", "-Wall", "-Wextra", "-Werror", str(source), "-o", str(cls.executable)], check=True)

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.source = self.root / "bundle" / "bundled-fs"
        self.source.parent.mkdir()
        self.documents = self.root / "Documents"
        self.documents.mkdir()
        self.target = self.documents / "fs"

    def install(self, success=True):
        result = subprocess.run([str(self.executable), str(self.source), str(self.target)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0 if success else 1, result.stderr)
        if not success:
            self.assertTrue(result.stderr.strip(), "failure must explain why installation failed")
        return result

    def seed(self):
        (self.source / "ux0/app/GAME").mkdir(parents=True)
        (self.source / "ux0/app/GAME/eboot.bin").write_bytes(b"complete guest file\0")
        (self.source / "empty").mkdir()

    def test_missing_bundle_keeps_original_behavior(self):
        self.install()
        self.assertFalse(self.target.exists())

    def test_recursive_install_keeps_existing_data_and_can_repeat(self):
        self.seed()
        self.install()
        installed = self.target / "ux0/app/GAME/eboot.bin"
        self.assertEqual(installed.read_bytes(), b"complete guest file\0")
        self.assertTrue((self.target / "empty").is_dir())
        installed.write_bytes(b"player data")
        (self.source / "new.bin").write_bytes(b"new")
        self.install()
        self.assertEqual(installed.read_bytes(), b"player data")
        self.assertEqual((self.target / "new.bin").read_bytes(), b"new")
        self.assertFalse(any(".bundled-" in p.name for p in self.target.rglob("*")))

    def test_localized_resources_upgrade_v1_once_and_preserve_saves(self):
        data = self.source / "ux0/app/PCSG00654/Data"
        data.mkdir(parents=True)
        (data / "CORE.DAT").write_bytes(b"proofread core")
        (data / "DATA.PAK").write_bytes(b"proofread data")
        installed = self.target / "ux0/app/PCSG00654/Data"
        installed.mkdir(parents=True)
        (installed / "CORE.DAT").write_bytes(b"v1 core")
        (installed / "DATA.PAK").write_bytes(b"v1 data")
        (self.target / ".bundled-l10n-v1").mkdir()
        save_path = "ux0/user/00/savedata/PCSG00654/save.bin"
        for root, content in ((self.source, b"bundled save"), (self.target, b"player save")):
            save = root / save_path
            save.parent.mkdir(parents=True)
            save.write_bytes(content)
        self.install()
        self.assertEqual((installed / "CORE.DAT").read_bytes(), b"proofread core")
        self.assertEqual((installed / "DATA.PAK").read_bytes(), b"proofread data")
        (installed / "CORE.DAT").write_bytes(b"later player edit")
        self.install()
        self.assertEqual((installed / "CORE.DAT").read_bytes(), b"later player edit")
        self.assertEqual((self.target / save_path).read_bytes(), b"player save")

    def test_conflict_returns_error_and_retry_completes(self):
        self.seed()
        self.target.mkdir()
        (self.target / "ux0").write_bytes(b"keep")
        self.install(success=False)
        self.assertEqual((self.target / "ux0").read_bytes(), b"keep")
        (self.target / "ux0").unlink()
        self.install()
        self.assertEqual((self.target / "ux0/app/GAME/eboot.bin").read_bytes(), b"complete guest file\0")

    def test_symlink_source_and_destination_never_escape(self):
        outside = self.root / "outside"
        outside.mkdir()
        (outside / "valuable").write_bytes(b"untouched")
        self.source.mkdir()
        for at, destination in ((self.source / "link", outside), (self.source / "broken", outside / "missing"), (self.target, outside), (self.documents, outside)):
            with self.subTest(path=at.name):
                if at == self.documents:
                    self.documents.rmdir()
                try:
                    at.symlink_to(destination, target_is_directory=True)
                except OSError as error:
                    self.skipTest(f"symlink creation unavailable: {error}")
                try:
                    self.install(success=False)
                    self.assertEqual((outside / "valuable").read_bytes(), b"untouched")
                    self.assertEqual(list(outside.iterdir()), [outside / "valuable"])
                finally:
                    at.unlink()
                    if self.target.exists():
                        self.target.rmdir()
        self.source.rmdir()
        self.source.symlink_to(outside, target_is_directory=True)
        self.install(success=False)

    @unittest.skipIf(os.name == "nt", "requires POSIX file size limits")
    def test_failed_copy_leaves_no_partial_file_and_can_retry(self):
        import resource
        import signal

        self.source.mkdir()
        (self.source / "large.bin").write_bytes(b"x" * 131072)
        self.target.mkdir()
        (self.target / "saved.bin").write_bytes(b"player save")

        def limit_file_size():
            resource.setrlimit(resource.RLIMIT_FSIZE, (1024, 1024))
            signal.signal(signal.SIGXFSZ, signal.SIG_IGN)

        result = subprocess.run([str(self.executable), str(self.source), str(self.target)], capture_output=True, text=True, preexec_fn=limit_file_size)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertTrue(result.stderr.strip())
        self.assertEqual(list(self.target.iterdir()), [self.target / "saved.bin"])
        self.install()
        self.assertEqual((self.target / "large.bin").read_bytes(), b"x" * 131072)
        self.assertEqual((self.target / "saved.bin").read_bytes(), b"player save")

    def test_temporary_collision_error_preserves_preexisting_file(self):
        self.source.mkdir()
        (self.source / "file").write_bytes(b"bundle")
        self.target.mkdir()
        collision = self.target / ".file.bundled-0"
        collision.write_bytes(b"player data")
        self.install(success=False)
        self.assertEqual(collision.read_bytes(), b"player data")
        self.assertFalse((self.target / "file").exists())
        collision.unlink()
        self.install()
        self.assertEqual((self.target / "file").read_bytes(), b"bundle")

    def test_existing_target_file_symlink_is_rejected(self):
        self.source.mkdir()
        (self.source / "file").write_bytes(b"bundle")
        self.target.mkdir()
        outside = self.root / "outside"
        outside.write_bytes(b"player data")
        try:
            (self.target / "file").symlink_to(outside)
        except OSError as error:
            self.skipTest(f"symlink creation unavailable: {error}")
        self.install(success=False)
        self.assertEqual(outside.read_bytes(), b"player data")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        FRONTEND = Path(sys.argv.pop(1)).resolve()
    unittest.main(verbosity=2)
