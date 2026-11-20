#!/usr/bin/env bash
set -euo pipefail
deps="$PWD/build-ios-app/device-deps"
mkdir -p "$deps"
if [ ! -f "$deps/MoltenVK/MoltenVK/static/MoltenVK.xcframework/ios-arm64/libMoltenVK.a" ]; then
  curl --fail --location --retry 3 https://github.com/KhronosGroup/MoltenVK/releases/download/v1.4.1/MoltenVK-ios.tar -o "$deps/moltenvk.tar"
  printf "54336b90212c390ed5935c96460aed3bf651ad7d3c0f0e956586ce18e9c0b701  %s\n" "$deps/moltenvk.tar" | shasum -a 256 -c -
  tar -xf "$deps/moltenvk.tar" -C "$deps"
fi
if [ ! -f "$deps/openssl/lib/libssl.a" ]; then
  curl --fail --location --retry 3 https://github.com/openssl/openssl/releases/download/openssl-4.0.1/openssl-4.0.1.tar.gz -o "$deps/openssl.tar.gz"
  printf "2db3f3a0d6ea4b59e1f094ace2c8cd536dffb87cdc39084c5afa1e6f7f37dd09  %s\n" "$deps/openssl.tar.gz" | shasum -a 256 -c -
  mkdir -p "$deps/openssl-source"
  tar -xzf "$deps/openssl.tar.gz" -C "$deps/openssl-source" --strip-components=1
  (cd "$deps/openssl-source"
    export CC="$(xcrun --sdk iphoneos -f clang)"
    export SDKROOT="$(xcrun --sdk iphoneos --show-sdk-path)"
    export CFLAGS="-isysroot $SDKROOT"
    export LDFLAGS="-isysroot $SDKROOT"
    export CROSS_TOP="$(xcode-select -p)/Platforms/iPhoneOS.platform/Developer"
    export CROSS_SDK="$(basename "$(xcrun --sdk iphoneos --show-sdk-path)")"
    perl Configure ios64-xcrun no-shared no-tests --prefix="$deps/openssl" --libdir=lib -miphoneos-version-min=15.0
    make -j3
    make install_sw
  )
fi
