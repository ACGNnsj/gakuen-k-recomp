from pathlib import Path
import importlib.util
import plistlib
import struct
import tempfile
from zipfile import ZipFile

frontend = Path(__file__).parent / "overrides/third_party/vita3k/vita3k/game-frontend/frontend.cpp"
assert "fs::create_directories(root_paths.get_patch_path(), path_error);" in frontend.read_text(encoding="utf-8"), "iOS must create the patch directory before get_patches iterates it"

spec = importlib.util.spec_from_file_location("verify_ios_app", Path(__file__).with_name("verify-ios-app.py"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


def executable(platform=2, signed=False, minos=0x100300):
    commands = struct.pack("<6I", 0x32, 24, platform, minos, 0x120500, 0)
    if signed:
        commands += struct.pack("<4I", 0x1d, 16, 72, 1)
    return struct.pack("<8I", 0xfeedfacf, 0x100000c, 0, 2, 1 + signed, len(commands), 0, 0) + commands


with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    ipa = root / "game.ipa"
    prefix = "Payload/gakuen-k.app/"
    info = {"CFBundleExecutable": "game", "CFBundlePackageType": "APPL", "CFBundleSupportedPlatforms": ["iPhoneOS"], "MinimumOSVersion": "16.3"}
    assets = {prefix + name + "/asset": b"asset" for name in ("data", "shaders-builtin", "icons")}
    files = {**assets, prefix + "game": executable(), prefix + "Info.plist": plistlib.dumps(info)}
    modules = "\n".join("_armrecomp_aot_init_" + name for name in module.MODULES)
    (root / "symbols.txt").write_text(modules)
    deps = root / "dependencies.txt"
    system_dep = "game:\n\t/usr/lib/libSystem.B.dylib (compatibility version 1.0.0)\n"
    deps.write_text(system_dep)

    def check(overrides=None, error=None):
        with ZipFile(ipa, "w") as archive:
            for path, data in (files | (overrides or {})).items():
                archive.writestr(path, data)
        try:
            module.verify(ipa, root)
        except (AssertionError, ValueError) as failure:
            if error is None or error not in str(failure):
                raise
        else:
            assert error is None, f"Accepted invalid IPA: {error}"

    check()
    check({prefix + "game": executable(platform=7)}, "platform")
    check({prefix + "game": executable(signed=True)}, "signature")
    check({prefix + "game": executable(minos=0x100200)}, "minimum")
    check({prefix + "Info.plist": plistlib.dumps(info | {"MinimumOSVersion": "15.0"})}, "minimum")
    check({prefix + "data/asset": b""}, "resources")
    for library in ("/opt/homebrew/lib/libssl.dylib", "@rpath/libMissing.dylib"):
        deps.write_text(f"game:\n\t{library} (compatibility version 1.0.0)\n")
        check(error="dependency")
    deps.write_text(system_dep)
    (root / "symbols.txt").write_text("")
    check(error="Missing static module")
print("IPA fixtures passed: device platform, minimum OS, unsigned binary, populated resources, symbols and dependencies")
