#!/usr/bin/env bash
set -euo pipefail
mkdir -p artifacts
exec > >(tee artifacts/build.log) 2>&1
xcodebuild -version
sdk=$(xcrun --sdk iphoneos --show-sdk-path)
cmake -S ci/ios-aot -B build-iphoneos -G Ninja \
  -DCMAKE_SYSTEM_NAME=iOS -DCMAKE_OSX_SYSROOT="$sdk" \
  -DCMAKE_OSX_ARCHITECTURES=arm64 -DCMAKE_OSX_DEPLOYMENT_TARGET=15.0 \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS_RELEASE='-O1 -DNDEBUG' \
  -DCMAKE_POLICY_VERSION_MINIMUM=3.5 -DRECOMP_JOBS=2 \
  -DGENERATED_DIR="$PWD/inputs/generated"
cmake --build build-iphoneos --parallel 2
xcrun libtool -static -o artifacts/libGakuenKAOT.a build-iphoneos/recomp/*.a
xcrun nm -gU artifacts/libGakuenKAOT.a > artifacts/symbols.txt
python3 - <<'PY'
from pathlib import Path
symbols = Path('artifacts/symbols.txt').read_text()
modules = ['eboot', 'libc', 'libfios2', 'fw_sysmodule', 'fw_libSceFt2', 'fw_libpvf', 'fw_libsystemgesture', 'fw_libscemp4', 'fw_libsceavplayer']
for module in modules:
    assert ('_armrecomp_aot_init_' + module) in symbols, module
print('Verified all nine static module initializers')
PY
xcrun vtool -show-build build-iphoneos/libgakuen_k_aot_link.dylib | tee artifacts/platform.txt
grep -q 'platform IOS' artifacts/platform.txt
file artifacts/libGakuenKAOT.a build-iphoneos/libgakuen_k_aot_link.dylib | tee artifacts/architecture.txt
mkdir -p artifacts/headers
cp inputs/third_party/recomp/recomp/runtime/aot_abi.h build-iphoneos/recomp/aot_static_modules.h artifacts/headers/
xcodebuild -create-xcframework -library artifacts/libGakuenKAOT.a -headers artifacts/headers -output artifacts/GakuenKAOT.xcframework
shasum -a 256 artifacts/libGakuenKAOT.a | tee artifacts/SHA256SUMS
