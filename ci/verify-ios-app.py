from pathlib import Path
import plistlib
import sys

MODULES = ("eboot", "libc", "libfios2", "fw_sysmodule", "fw_libSceFt2", "fw_libpvf", "fw_libsystemgesture", "fw_libscemp4", "fw_libsceavplayer")

def verify(app, evidence):
    info = plistlib.loads((app / "Info.plist").read_bytes())
    assert info["CFBundlePackageType"] == "APPL", "Not an application bundle"
    assert info["CFBundleSupportedPlatforms"] == ["iPhoneOS"], "Not an iPhoneOS bundle"
    assert (app / info["CFBundleExecutable"]).is_file(), "Missing main executable"
    for name in ("data", "shaders-builtin", "icons"):
        assert (app / name).is_dir(), "Missing runtime resources: " + name
    symbols = (evidence / "symbols.txt").read_text()
    for name in MODULES:
        assert "_armrecomp_aot_init_" + name in symbols, "Missing static module: " + name
    for line in (evidence / "dependencies.txt").read_text().splitlines()[1:]:
        library = line.strip().split(" (", 1)[0]
        if library.startswith(("/System/Library/", "/usr/lib/")):
            continue
        if library.startswith("@rpath/"):
            assert (app / "Frameworks" / library.removeprefix("@rpath/")).is_file(), "Missing embedded library: " + library
        else:
            raise AssertionError("Non-device library dependency: " + library)
    assert not any(app.rglob("ssd_aot_*.dll")), "AOT DLLs must not be bundled"
    print("Verified iPhoneOS app metadata, resources, nine static modules and main executable dependency closure")

if __name__ == "__main__":
    verify(Path(sys.argv[1]), Path(sys.argv[2]))
