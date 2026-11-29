#!/usr/bin/env python3
"""Package the single-game Android APK using only the installed SDK/JDK."""
import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import platform
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SDL_JAVA = ROOT / "third_party/vita3k/external/sdl/android-project/app/src/main/java"
VITA = ROOT / "third_party/vita3k"
SYSTEM_LIBS = {
    "libandroid.so", "liblog.so", "libm.so", "libc.so", "libdl.so",
    "libvulkan.so", "libEGL.so", "libGLESv1_CM.so", "libGLESv2.so",
    "libz.so", "libOpenSLES.so", "libaaudio.so", "libnativewindow.so",
    "libjnigraphics.so", "libmediandk.so", "libcamera2ndk.so", "libsync.so",
    "libbinder_ndk.so",
}


def run(args, **kwargs):
    subprocess.run([str(x) for x in args], check=True, **kwargs)


def android_tools():
    sdk = Path(os.environ["ANDROID_HOME"])
    java_home = Path(os.environ["JAVA_HOME"])
    if not sdk.is_dir() or not java_home.is_dir():
        raise RuntimeError("ANDROID_HOME and JAVA_HOME must name installed SDK/JDK directories")
    suffix = ".exe" if os.name == "nt" else ""
    build_tools = sorted((sdk / "build-tools").glob("*"), key=lambda p: tuple(map(int, re.findall(r"\d+", p.name))))
    if not build_tools:
        raise RuntimeError(f"No Android build-tools found under {sdk / 'build-tools'}")
    platform_dir = sdk / "platforms/android-35"
    if not (platform_dir / "android.jar").is_file():
        raise RuntimeError(f"Missing API 35 platform: {platform_dir}")
    return sdk, java_home, build_tools[-1], platform_dir / "android.jar", suffix


def java_sources():
    return sorted((ROOT / "android/java").rglob("*.java")) + sorted(SDL_JAVA.rglob("*.java"))


def compile_shell(work, sdk, java_home, android_jar, suffix):
    sources = java_sources()
    if not sources or not SDL_JAVA.is_dir():
        raise RuntimeError("Android Java shell or vendored SDL Java sources are missing")
    classes = work / "classes"
    classes.mkdir()
    javac = java_home / "bin" / f"javac{suffix}"
    run([javac, "-encoding", "UTF-8", "-source", "8", "-target", "8",
         "-classpath", android_jar, "-d", classes, *sources])
    check = ROOT / "ci/SeedFilesCheck.java"
    checks = work / "checks"
    checks.mkdir()
    run([javac, "-encoding", "UTF-8", "-classpath", classes, "-d", checks, check])
    run([java_home / "bin" / f"java{suffix}", "-cp", os.pathsep.join(map(str, (classes, checks))), "org.gakuenk.SeedFilesCheck"])
    return classes


def tree_files(directory):
    for source in sorted(directory.rglob("*")):
        if source.is_symlink():
            raise RuntimeError(f"Seed symlinks are not supported: {source}")
        if source.is_file():
            yield source


def manifest_files(fs_root):
    entries = []
    sources = []
    runtime = [
        (VITA / "data", PurePosixPath("runtime/data")),
        (VITA / "vita3k/shaders-builtin", PurePosixPath("runtime/shaders-builtin")),
        (VITA / "vita3k/icons", PurePosixPath("runtime/icons")),
    ]
    copying = VITA / "COPYING.txt"
    if not copying.is_file():
        raise RuntimeError(f"Missing required license file: {copying}")
    sources.append((copying, PurePosixPath("runtime/COPYING.txt")))
    for directory, target in runtime:
        if not directory.is_dir():
            raise RuntimeError(f"Missing runtime asset directory: {directory}")
        for source in tree_files(directory):
            sources.append((source, target / source.relative_to(directory).as_posix()))
    if fs_root:
        fs_root = fs_root.resolve(strict=True)
        if not (fs_root / "ux0/app/PCSG00654/eboot.bin").is_file():
            raise RuntimeError("--fs must contain ux0/app/PCSG00654/eboot.bin")
        selected = [
            (PurePosixPath("os0"), fs_root / "os0"),
            (PurePosixPath("sa0"), fs_root / "sa0"),
            (PurePosixPath("ux0/app/PCSG00654"), fs_root / "ux0/app/PCSG00654"),
            (PurePosixPath("ux0/license/PCSG00654"), fs_root / "ux0/license/PCSG00654"),
        ]
        # Static AOT still needs the original modules for guest loading and verification.
        for name in ("libSceFt2", "libpvf", "libsystemgesture", "libscemp4", "libsceavplayer"):
            rel = PurePosixPath(f"vs0/sys/external/{name}.suprx")
            if not (fs_root / rel).is_file():
                raise RuntimeError(f"Missing required firmware module: {rel}")
            selected.append((rel, fs_root / rel))
        for rel, directory in selected:
            if not directory.exists():
                raise RuntimeError(f"Missing selected seed path: {directory}")
            if directory.is_dir():
                sources.extend((p, PurePosixPath("fs") / rel / p.relative_to(directory).as_posix())
                               for p in tree_files(directory))
            elif directory.is_file():
                sources.append((directory, PurePosixPath("fs") / rel))
    seen = set()
    for source, target in sorted(sources, key=lambda row: row[1].as_posix()):
        if (any(p.is_symlink() for p in (source, *source.parents))
                or not re.fullmatch(r"(fs|runtime)/[A-Za-z0-9_./ -]+", target.as_posix())
                or ".." in target.parts or target in seen):
            raise RuntimeError(f"Unsafe, duplicate or unsupported seed path: {source}")
        seen.add(target)
        size, digest = hash_file(source)
        entries.append(f"{target.as_posix()}\t{size}\t{digest}\n")
    return sources, "".join(entries).encode("utf-8")


def hash_file(path):
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(block)
            digest.update(block)
    return size, digest.hexdigest()


def native_libraries(native_dir, sdk, stage=None, strip=False):
    if not native_dir.is_dir():
        raise RuntimeError(f"Native output directory does not exist: {native_dir}")
    cache = native_dir / "CMakeCache.txt"
    text = cache.read_text(encoding="utf-8") if cache.is_file() else ""
    cached = re.search(r"^(?:CMAKE_ANDROID_NDK|ANDROID_NDK):[^=]*=(.+)$", text, re.MULTILINE)
    tool = re.search(r"^CMAKE_AR:[^=]*=(.+)/toolchains/llvm/", text, re.MULTILINE)
    ndk_value = (cached or tool).group(1).strip() if cached or tool else os.environ.get("ANDROID_NDK_ROOT")
    if not ndk_value:
        raise RuntimeError("Native CMakeCache or ANDROID_NDK_ROOT must identify the matching NDK")
    ndk = Path(ndk_value)
    host = {"Windows": "windows-x86_64", "Linux": "linux-x86_64", "Darwin": "darwin-x86_64"}.get(platform.system())
    if not host:
        raise RuntimeError(f"Unsupported host for NDK tools: {platform.system()}")
    prebuilt = ndk / "toolchains/llvm/prebuilt" / host
    suffix = ".exe" if os.name == "nt" else ""
    readelf = prebuilt / "bin" / f"llvm-readelf{suffix}"
    llvm_strip = prebuilt / "bin" / f"llvm-strip{suffix}"
    libcxx = prebuilt / "sysroot/usr/lib/aarch64-linux-android/libc++_shared.so"
    if not readelf.is_file() or not libcxx.is_file():
        raise RuntimeError(f"NDK {ndk} lacks arm64 llvm-readelf or libc++_shared.so")
    if strip and not llvm_strip.is_file():
        raise RuntimeError(f"NDK {ndk} lacks llvm-strip")
    available = {}
    for source in native_dir.rglob("*.so"):
        if source.name in available:
            raise RuntimeError(f"Ambiguous native library: {source.name}")
        available[source.name] = source
    available["libc++_shared.so"] = libcxx
    needed = ["libgakuen-k.so", "libSDL3.so", "libc++_shared.so"]
    resolved = {}
    while needed:
        name = needed.pop()
        if name in resolved or name in SYSTEM_LIBS:
            continue
        source = available.get(name)
        if not source:
            raise RuntimeError(f"Missing non-system native dependency {name} in {native_dir}")
        header = subprocess.run([str(readelf), "-h", str(source)], check=True, capture_output=True, text=True).stdout
        if "AArch64" not in header:
            raise RuntimeError(f"Expected ARM64 ELF: {source}")
        dynamic = subprocess.run([str(readelf), "-d", str(source)], check=True, capture_output=True, text=True).stdout
        resolved[name] = source
        for dep in re.findall(r"Shared library: \[(.*?)\]", dynamic):
            if dep not in SYSTEM_LIBS and dep not in resolved:
                needed.append(dep)
    if strip:
        if stage is None:
            raise RuntimeError("strip requires a staging directory")
        stage.mkdir(parents=True, exist_ok=True)
        for name, source in list(resolved.items()):
            if name == "libc++_shared.so":
                continue  # NDK ships it stripped
            staged = stage / source.name
            shutil.copyfile(source, staged)
            before = staged.stat().st_size
            run([llvm_strip, staged])
            print(f"stripped {name}: {before} -> {staged.stat().st_size}")
            resolved[name] = staged
    return resolved


def create_signing(output, java_home, suffix):
    signing = output.parent / "signing"
    signing.mkdir(parents=True, exist_ok=True)
    keystore = signing / "gakuen-k-release.jks"
    password_file = signing / "keystore.pass"
    if keystore.exists() and not password_file.is_file():
        raise RuntimeError(f"Existing keystore has no password file: {keystore}")
    if not password_file.exists():
        password_file.write_text(secrets.token_urlsafe(32), encoding="ascii")
        try:
            password_file.chmod(0o600)
        except OSError:
            pass
    if not keystore.exists():
        signing_env = dict(os.environ, GK_ANDROID_SIGN_PASS=password_file.read_text(encoding="ascii"))
        run([java_home / "bin" / f"keytool{suffix}", "-genkeypair", "-noprompt", "-keystore", keystore,
             "-storepass:env", "GK_ANDROID_SIGN_PASS", "-keypass:env", "GK_ANDROID_SIGN_PASS", "-alias", "gakuenk",
             "-dname", "CN=Gakuen K", "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000"], env=signing_env)
    return keystore, password_file


def add_file(archive, source, name):
    info = zipfile.ZipInfo(name.as_posix(), date_time=(2009, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_STORED
    info.file_size = source.stat().st_size
    with source.open("rb") as inp, archive.open(info, "w") as out:
        shutil.copyfileobj(inp, out, 1024 * 1024)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path, help="arm64 native output directory")
    parser.add_argument("--output", type=Path, help="output APK path")
    parser.add_argument("--fs", type=Path, help="optional Vita filesystem root to seed")
    parser.add_argument("--compile-only", action="store_true", help="compile Java shell and run SeedFilesCheck")
    parser.add_argument("--shell-only", action="store_true", help="package shell/assets without native libraries")
    parser.add_argument("--debuggable", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        sdk, java_home, build_tools, android_jar, suffix = android_tools()
        with tempfile.TemporaryDirectory(prefix="gakuenk-apk-") as temporary:
            work = Path(temporary)
            classes = compile_shell(work, sdk, java_home, android_jar, suffix)
            if args.compile_only:
                print("PASS Android Java shell compiles against API 35; SeedFilesCheck passed")
                return 0
            if not args.output:
                parser.error("--output is required unless --compile-only is used")
            if not args.shell_only and not args.native:
                parser.error("--native is required unless --shell-only is used")
            output = args.output.resolve()
            output.parent.mkdir(parents=True, exist_ok=True)
            sources, seed_manifest = manifest_files(args.fs)
            libraries = {} if args.shell_only else native_libraries(
                args.native.resolve(), sdk, work / "stripped", strip=not args.debuggable)
            d8_jar = build_tools / "lib/d8.jar"
            aapt2 = build_tools / f"aapt2{suffix}"
            zipalign = build_tools / f"zipalign{suffix}"
            apksigner = build_tools / "lib/apksigner.jar"
            for required in (d8_jar, aapt2, zipalign, apksigner):
                if not required.is_file():
                    raise RuntimeError(f"Missing Android build tool: {required}")
            base = work / "base.apk"
            generated = work / "generated"
            run([aapt2, "link", "-o", base, "--manifest", ROOT / "android/AndroidManifest.xml",
                 "-I", android_jar, "--min-sdk-version", "28", "--target-sdk-version", "35",
                 "--version-code", "1", "--version-name", "0.1.0", "--java", generated,
                 *(["--debug-mode"] if args.debuggable else [])])
            dex_dir = work / "dex"
            dex_dir.mkdir()
            class_jar = work / "classes.jar"
            with zipfile.ZipFile(class_jar, "w") as archive:
                for source in sorted(classes.rglob("*.class")):
                    archive.write(source, source.relative_to(classes).as_posix())
            run([java_home / "bin" / f"java{suffix}", "-cp", d8_jar, "com.android.tools.r8.D8",
                 "--min-api", "28", "--lib", android_jar, "--output", dex_dir, class_jar])
            unsigned = work / "unsigned.apk"
            shutil.copyfile(base, unsigned)
            with zipfile.ZipFile(unsigned, "a", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
                add_file(archive, dex_dir / "classes.dex", PurePosixPath("classes.dex"))
                for source, name in sources:
                    add_file(archive, source, PurePosixPath("assets/seed") / name)
                manifest_path = work / "seed-manifest.tsv"
                manifest_path.write_bytes(seed_manifest)
                add_file(archive, manifest_path, PurePosixPath("assets/seed-manifest.tsv"))
                for name, source in sorted(libraries.items()):
                    add_file(archive, source, PurePosixPath("lib/arm64-v8a") / name)
            with zipfile.ZipFile(unsigned) as archive:
                if len(archive.namelist()) != len(set(archive.namelist())):
                    raise RuntimeError("Duplicate APK ZIP entries")
                bad = archive.testzip()
                if bad:
                    raise RuntimeError(f"APK ZIP CRC failure in {bad}")
                expected = {row.split("\t")[0]: row.split("\t")[1:] for row in seed_manifest.decode("utf-8").splitlines()}
                for source, name in sources:
                    entry = (PurePosixPath("assets/seed") / name).as_posix()
                    expected_size, expected_hash = expected[name.as_posix()]
                    digest = hashlib.sha256()
                    size = 0
                    with archive.open(entry) as content:
                        for block in iter(lambda: content.read(1024 * 1024), b""):
                            digest.update(block); size += len(block)
                    if size != int(expected_size) or digest.hexdigest() != expected_hash:
                        raise RuntimeError(f"APK asset verification failed: {entry}")
            aligned = work / "aligned.apk"
            run([zipalign, "-P", "16", "-f", "4", unsigned, aligned])
            if args.shell_only:
                shutil.copyfile(aligned, output)
            else:
                keystore, password_file = create_signing(output, java_home, suffix)
                signed = work / "signed.apk"
                signer = [java_home / "bin" / f"java{suffix}", "-jar", apksigner]
                signing_env = dict(os.environ, GK_ANDROID_SIGN_PASS=password_file.read_text(encoding="ascii"))
                run([*signer, "sign", "--ks", keystore, "--ks-key-alias", "gakuenk",
                     "--ks-pass", "env:GK_ANDROID_SIGN_PASS", "--key-pass", "env:GK_ANDROID_SIGN_PASS",
                     "--out", signed, aligned], env=signing_env)
                run([*signer, "verify", "--verbose", signed])
                shutil.move(signed, output)  # cross-drive safe (temp may live on C:, output on D:)
            print(f"APK ready: {output}")
            return 0
    except (KeyError, OSError, RuntimeError, subprocess.CalledProcessError, zipfile.BadZipFile, zipfile.LargeZipFile) as error:
        print(f"package-android: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
