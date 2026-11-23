#!/usr/bin/env bash
set -euo pipefail
mkdir -p artifacts-app
exec > >(tee artifacts-app/build.log) 2>&1
xcodebuild -version
sdk=$(xcrun --sdk iphoneos --show-sdk-path)
cp -R ci/overrides/. inputs/
bash ci/prepare-ios-deps.sh
cmake -S inputs/third_party/vita3k -B build-ios-app -G Ninja \
  -DCMAKE_SYSTEM_NAME=iOS -DCMAKE_OSX_SYSROOT="$sdk" \
  -DCMAKE_OSX_ARCHITECTURES=arm64 -DCMAKE_OSX_DEPLOYMENT_TARGET=16.3 \
  -DCMAKE_BUILD_TYPE=Release -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
  -DCMAKE_XCODE_ATTRIBUTE_CODE_SIGNING_ALLOWED=NO \
  -DCMAKE_XCODE_ATTRIBUTE_CODE_SIGNING_REQUIRED=NO \
  -DVITA3K_GAMES_ONLY=ON -DVITA3K_DYNARMIC=OFF -DUSE_LTO=RELEASE_ONLY \
  -DUSE_DISCORD_RICH_PRESENCE=OFF -DRECOMP_JOBS=2 \
  -DVITA3K_STATIC_AOT_SOURCE="$PWD/inputs/third_party/recomp/recomp" \
  -DVITA3K_STATIC_AOT_GENERATED="$PWD/inputs/generated" \
  -DRECOMP_MODULES="eboot;libc;libfios2;fw_sysmodule;fw_libSceFt2;fw_libpvf;fw_libsystemgesture;fw_libscemp4;fw_libsceavplayer" \
  -DFFMPEG_GIT_SHA=e744193 -DSDL_SHARED=OFF -DSDL_STATIC=ON \
  -DCAPSTONE_BUILD_MACOS_THIN=ON \
  -DOPENSSL_ROOT_DIR="$PWD/build-ios-app/device-deps/openssl" \
  -DOPENSSL_USE_STATIC_LIBS=ON \
  -DOPENSSL_INCLUDE_DIR="$PWD/build-ios-app/device-deps/openssl/include" \
  -DOPENSSL_CRYPTO_LIBRARY="$PWD/build-ios-app/device-deps/openssl/lib/libcrypto.a" \
  -DOPENSSL_SSL_LIBRARY="$PWD/build-ios-app/device-deps/openssl/lib/libssl.a" \
  -DMOLTENVK_ROOT="$PWD/build-ios-app/device-deps/MoltenVK/MoltenVK"
cmake --build build-ios-app --target gakuen-k --parallel 3
app=build-ios-app/bin/gakuen-k.app
test -d "$app"
xcrun actool ci/AppIcon.xcassets --compile "$app" --platform iphoneos \
  --minimum-deployment-target 16.3 --app-icon AppIcon \
  --output-partial-info-plist artifacts-app/icon-info.plist
/usr/libexec/PlistBuddy -c "Merge artifacts-app/icon-info.plist" "$app/Info.plist"
executable=$(/usr/libexec/PlistBuddy -c "Print CFBundleExecutable" "$app/Info.plist")
binary="$app/$executable"
xcrun vtool -show-build "$binary" | tee artifacts-app/platform.txt
xcrun lipo -archs "$binary" | tee artifacts-app/architecture.txt
xcrun otool -L "$binary" | tee artifacts-app/dependencies.txt
xcrun nm -gU "$binary" > artifacts-app/symbols.txt
mkdir -p artifacts-app/Payload
ditto "$app" artifacts-app/Payload/gakuen-k.app
(cd artifacts-app && ditto -c -k --keepParent Payload gakuen-k-unsigned.ipa)
rm -r artifacts-app/Payload
shasum -a 256 "$binary" artifacts-app/gakuen-k-unsigned.ipa | tee artifacts-app/SHA256SUMS
python3 ci/verify-ios-app.py artifacts-app/gakuen-k-unsigned.ipa artifacts-app "$(awk 'NR == 1 {print $1}' artifacts-app/SHA256SUMS)"
