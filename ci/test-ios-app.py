from pathlib import Path
import importlib.util
import plistlib
import tempfile

spec = importlib.util.spec_from_file_location("verify_ios_app", Path(__file__).with_name("verify-ios-app.py"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    app, evidence = root / "game.app", root / "evidence"
    app.mkdir()
    evidence.mkdir()
    (app / "Info.plist").write_bytes(plistlib.dumps({"CFBundleExecutable": "game", "CFBundlePackageType": "APPL", "CFBundleSupportedPlatforms": ["iPhoneOS"]}))
    (app / "game").touch()
    for name in ("data", "shaders-builtin", "icons"):
        (app / name).mkdir()
    (evidence / "symbols.txt").write_text("\n".join("_armrecomp_aot_init_" + name for name in module.MODULES))
    dependencies = evidence / "dependencies.txt"
    dependencies.write_text("game:\n\t/usr/lib/libSystem.B.dylib (compatibility version 1.0.0)\n")
    module.verify(app, evidence)
    for text in ("game:\n\t/opt/homebrew/lib/libssl.dylib (compatibility version 1.0.0)\n", "game:\n\t@rpath/libMissing.dylib (compatibility version 1.0.0)\n"):
        dependencies.write_text(text)
        try:
            module.verify(app, evidence)
        except AssertionError:
            pass
        else:
            raise AssertionError("Accepted a host or missing dynamic library")
    dependencies.write_text("game:\n\t/usr/lib/libSystem.B.dylib (compatibility version 1.0.0)\n")
    (evidence / "symbols.txt").write_text("")
    try:
        module.verify(app, evidence)
    except AssertionError:
        pass
    else:
        raise AssertionError("Accepted missing static module initializers")
print("iOS bundle verification: valid app accepted; host/missing libraries and missing static modules rejected")
