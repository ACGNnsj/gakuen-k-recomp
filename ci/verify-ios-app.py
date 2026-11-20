from hashlib import sha256
from pathlib import Path
import plistlib
import struct
import sys
from zipfile import ZipFile

MODULES = ("eboot", "libc", "libfios2", "fw_sysmodule", "fw_libSceFt2", "fw_libpvf", "fw_libsystemgesture", "fw_libscemp4", "fw_libsceavplayer")
PREFIX = "Payload/gakuen-k.app/"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify_macho(binary):
    require(len(binary) >= 32, "Truncated Mach-O header")
    magic, cpu, _, kind, count, size, _, _ = struct.unpack_from("<8I", binary)
    require((magic, cpu, kind) == (0xfeedfacf, 0x100000c, 2), "Expected a thin ARM64 Mach-O executable")
    end = 32 + size
    require(end <= len(binary) and count <= size // 8, "Invalid Mach-O load command table")
    offset, platforms = 32, []
    for _ in range(count):
        require(offset + 8 <= end, "Truncated Mach-O load command")
        command, length = struct.unpack_from("<2I", binary, offset)
        require(length >= 8 and length % 8 == 0 and offset + length <= end, "Invalid Mach-O command size")
        require(command != 0x1d, "Unexpected Mach-O code signature")  # LC_CODE_SIGNATURE
        if command == 0x32:  # LC_BUILD_VERSION
            require(length >= 24, "Truncated Mach-O build version")
            platforms.append(struct.unpack_from("<2I", binary, offset + 8))
        offset += length
    require(offset == end, "Incomplete Mach-O load command table")
    require([platform for platform, _ in platforms] == [2], "Expected Mach-O platform iOS device, not simulator")
    require(platforms[0][1] == 0x100300, "Expected Mach-O minimum iOS 16.3")


def verify(ipa, evidence, binary_sha=None):
    with ZipFile(ipa) as archive:
        entries = archive.infolist()
        names = {entry.filename for entry in entries}
        require(len(names) == len(entries), "Duplicate IPA member")
        require(archive.testzip() is None, "IPA member failed its CRC check")
        info = plistlib.loads(archive.read(PREFIX + "Info.plist"))
        require(info["CFBundlePackageType"] == "APPL", "Not an application bundle")
        require(info["CFBundleSupportedPlatforms"] == ["iPhoneOS"], "Not an iPhoneOS bundle")
        require(info["MinimumOSVersion"] == "16.3", "Expected plist minimum iOS 16.3")
        executable = info["CFBundleExecutable"]
        require(executable and "/" not in executable and "\\" not in executable and executable not in {".", ".."}, "Invalid executable name")
        binary = archive.read(PREFIX + executable)
        verify_macho(binary)
        if binary_sha is not None:
            require(sha256(binary).hexdigest() == binary_sha, "Packaged binary differs from inspected binary")
        for name in ("data", "shaders-builtin", "icons"):
            require(any(entry.filename.startswith(PREFIX + name + "/") and entry.file_size and not entry.is_dir() for entry in entries), "Missing runtime resources: " + name)
        require(not any("/_CodeSignature/" in name or name.endswith("/embedded.mobileprovision") for name in names), "Unexpected bundle signature or profile")
        require(not any(Path(name).name.startswith("ssd_aot_") and name.endswith(".dll") for name in names), "AOT DLLs must not be bundled")
    symbols = {line.split()[-1] for line in (evidence / "symbols.txt").read_text().splitlines() if line.strip()}
    for name in MODULES:
        require("_armrecomp_aot_init_" + name in symbols, "Missing static module: " + name)
    libraries = (evidence / "dependencies.txt").read_text().splitlines()[1:]
    require(bool(libraries), "Missing dynamic dependency report")
    for line in libraries:
        library = line.strip().split(" (", 1)[0]
        require(library.startswith(("/System/Library/", "/usr/lib/")), "Non-system dependency: " + library)
    print("Verified final IPA: unsigned iPhoneOS ARM64, iOS 16.3 minimum, populated resources, nine static modules and system-only dependencies")


if __name__ == "__main__":
    verify(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
