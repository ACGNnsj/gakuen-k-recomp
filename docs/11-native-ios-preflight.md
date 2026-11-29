# Native execution and iOS prerequisites

## Verified scope (2026-11-20)

Windows NativeCPU, explicitly selected with `SSD_AOT_NATIVE=1`, reached the opening movie, title, mode select, new-game name entry, Chinese prologue and hallway. Window-title samples measured about 30 FPS during the movie and 59–60 FPS in the title/menu and tested dialogue. These are scene samples, not a full-game performance result.

Saving to slot 1 in a separate test copy with no imported user saves produced a populated slot. After restarting the executable, Continue restored the same character, background and Chinese dialogue. A further confirm advanced to the next line. The reload log identified `CPU: native code only (NativeCPU)` and counted 450,214,853 native instructions, zero JIT instructions and zero native-to-JIT transfers. Dispatcher escapes still occurred: those are native dispatcher transfers, not evidence that JIT ran.

This verifies one local save/restart/load round trip and the opening sequence. Other routes, later module loads, Vita save import/export and iOS remain unverified. The Windows profile retains its conservative JIT-enabled default; this experiment explicitly overrides it.

## Changes needed for native execution

- The shared translator now implements ARM and Thumb `UQSUB8`: four unsigned byte subtractions saturated at zero, operands captured before the destination changes, and no flag updates. PC operands remain unsupported. This removed eight unsupported instructions from the tested libc translation.
- The module manifest now includes `libsystemgesture`, `libscemp4` and `libsceavplayer`, in addition to the six earlier modules. Native execution previously stopped when gesture code or the movie player first ran.
- The Gakuen K dump-collection hook requests System Gesture and AVPlayer before collecting ELFs. AVPlayer also loads its MP4 dependency. An unattended 45-second dump from a fresh user state collected all nine manifest modules without navigating past the notices.

Normalize dumped ELF basenames before translation, as the installer does. Translating an address-prefixed dump filename directly can give the AOT descriptor a name that does not match the runtime module reservation. This caused relocation and a stalled native run in an earlier probe. No runtime reservation change was needed.

The fresh unattended dump was independently normalized, translated and compiled into nine DLLs in a separate build directory. All nine code hashes matched the manually collected chain. That fresh DLL set also played the opening movie under NativeCPU; a window-title sample measured 31 FPS, and screenshot `gakuen-k_2026-11-20_104121.png` records the movie frame. `libpvf` still has one `stc` and one `svc` marked unsupported; the tested sequence did not encounter them. Zero JIT instructions in this run does not prove every translated path is supported.

## Repeating the checks

Use the existing local dump, firmware and installer workflow. Generated ELFs, C++ and DLLs remain local build artifacts.

1. Rebuild the Gakuen K executable with the dump-collection hook. Collect ELFs using the manifest’s 45-second unattended dump setting and verify that all nine module names are present.
2. Normalize each ELF filename, translate the complete manifest and build all nine AOT DLLs. Do not reuse the previous six-module chain for this check.
3. In an isolated test copy, set `SSD_AOT_NATIVE=1` and `SSD_AOT_COUNT=1` before launching. Confirm the NativeCPU startup log, play the movie and enter dialogue. Save into an unused slot, close the executable, restart with the same native settings and load that slot. Check the restored dialogue and a subsequent advance.
4. Inspect final counters for zero JIT instructions and zero native-to-JIT transfers. Merely seeing a window or a save filename is insufficient: the game initializes slot files before any slot is populated.

Run the standalone translator regression from the repository root with Python, the recompiler’s Capstone dependency and a GCC/Clang-compatible C++20 compiler:

```sh
python third_party/recomp/recomp/tests/test_uqsub8.py /path/to/c++
```

It decodes eight ARM/Thumb encodings including destination/source aliases, compiles the emitted C++, and compares all guest registers and flags against a scalar oracle for 524,288 cases. The regression failed before UQSUB8 support and passed after it.

## Local evidence identifiers

The isolated native test’s screenshots are named `gakuen-k_2026-11-20_<time>.png`: `095259` shows the movie; `095542` shows mode select; `100045` shows Chinese dialogue; `101442` is the dialogue before saving; `101459` shows the populated slot; `102537` shows the same restored dialogue; `102543` shows the next line. They are local validation artifacts, not repository assets.

The populated `savedata/game/game000.bin` payload was 1,044 bytes with SHA-256 `1aad953b4e8bcd06c03125a374fa96b99d3d3999b73dcd68e0a790bf8577158c`. Its existence alone is not the load result; the restored screenshots and subsequent advance establish that result.

## Static module registration

The recompiler now supports `RECOMP_STATIC=ON`. Each module uses its own generated-code namespace and initialization symbol; shared ABI types stay in `armrecomp`. This isolates guest functions, inline helpers, guest-memory pointers and host hooks that previously lived in separate DLLs. CMake generates a registry that directly references each initializer so the linker retains the wrappers and their generated code. `RECOMP_STATIC=OFF` remains the default DLL build.

The Vita3K CPU target accepts `VITA3K_STATIC_AOT_SOURCE` (the recompiler source directory) and `VITA3K_STATIC_AOT_GENERATED` (the complete generated module directory). Supply both paths and the nine-module `RECOMP_MODULES` list when configuring a dedicated games-only build. Set `VITA3K_DYNARMIC=OFF` to omit the JIT implementation entirely. This static configuration exposes only the Gakuen K game target because the shared CPU and frontend are bound to its module set; use a separate normal build directory for other titles.

The static frontend selects `SSD_AOT=static` by default. Existing environment overrides still win: unset an inherited DLL path or use `SSD_AOT=static`; other values do not register static modules. The static profile defaults to `jit=false`; existing INI overrides remain in effect. For a no-JIT run also ensure `SSD_AOT_NATIVE=1`. Runtime module ABI checks, guest-code hashes, reservations and dispatch use the existing common path.

The standalone check below generates two modules with identical guest addresses and symbol names, links and runs them together, and checks isolated memory/host hooks, invalid ABI rejection and resume entries. On Windows it also builds both modules in the default DLL mode.

```sh
python third_party/recomp/recomp/tests/test_static_modules.py /path/to/cmake
```

## Static host evidence (2026-11-20)

A Windows x64 build with `VITA3K_DYNARMIC=OFF` linked all nine generated modules into the executable. Its build graph contained no `dynarmic_cpu.cpp` object, and the isolated test copy contained no `ssd_aot_*.dll`. The runtime log selected `Recompiled modules: static`, reported nine statically linked modules, and verified the loaded guest modules against the same code hashes as the DLL chain.

Actual screenshots, checked independently of driver labels, show the opening movie (`112054`, about 30 FPS), title (`112316`, 60 FPS), Chinese prologue (`112650`) and hallway dialogue (`112753`, 60 FPS), then a populated first save slot (`113348`). Filenames use the same timestamp prefix described above. The initial driver sent notice-confirm keys too early; its first screenshot labelled movie was still a notice and is not movie evidence.

After closing and restarting the executable, Continue restored the saved hallway dialogue (`114638`). Its PNG SHA-256 exactly matched the before-save image (`112753`): `cb4e99f826a6e429f1ca0689a3e37cec44ba56087a7809ad1b86cf8d9e4d9b5c`. A further confirm triggered a scene transition; screenshot `114643` caught the fade, so it is not evidence of a subsequent dialogue line. The reload counter snapshot recorded 2,949,988,560 native instructions, zero JIT instructions and zero native-to-JIT calls.

The static slot payload was 1,044 bytes, SHA-256 `a4ae689a8768a156ff9448a7188c1f10a28bc975b8c2befa69b31eaa27c86dee`. The tested executable SHA-256 was `7776587638043eb9074fbb2da38c5784dd9d1dcf193b1855fb0377a954a4a30d`. The later CMake-only sibling-target guard was separately reconfigured and rebuilt successfully; the gameplay run used the already-staged executable.

The standalone static module test passed, including execution with isolated memory/hooks and the Windows DLL compatibility build. A reconfigured game build also verified that the Gakuen K target exists while the three sibling game targets are absent in static mode.

## iPhoneOS cross-compilation evidence (2026-11-20)

[GitHub Actions run 44672865525](https://github.com/ACGNnsj/gakuen-k-recomp/actions/runs/44672865525) succeeded at commit `955814729f0a6823e39e2ef6c1d47f241dd77047`. The `macos-15` job used Xcode 16.4, AppleClang 17 and the iPhoneOS 18.5 SDK, targeting device ARM64 with a minimum iOS version of 15.0. All nine real generated modules compiled and linked together. The link probe was a Mach-O ARM64 library whose `LC_BUILD_VERSION` reported `platform IOS`; this was a link check, not execution on an Apple device.

The downloaded `gakuen-k-iphoneos-aot` artifact contains `libGakuenKAOT.a`, `GakuenKAOT.xcframework`, ABI/registry headers, build logs, symbol inventory and platform/architecture reports. All nine module initializer symbols were verified. Both copies of the static library have SHA-256 `614757ba84211f610319ed42e56078591ef4e1b243e3c36c9dfbc6276a0a5003`. The workflow retains Actions artifacts for seven days.

The source-only workflow is [ios.yml](../.github/workflows/ios.yml), with build and validation in [build-ios-aot.sh](../ci/build-ios-aot.sh). Generated C++ and the matching recompiler sources were supplied as a checksum-pinned private Release input archive, outside Git history. This workflow depends on that private archive; a source checkout alone does not reproduce these game-derived modules. No ROM, firmware binaries, saves or credentials were included in the input archive.

## Unsigned iPhoneOS application

[GitHub Actions run 44693699201](https://github.com/ACGNnsj/gakuen-k-recomp/actions/runs/44693699201) built the games-only Vita3K runtime and nine static AOT modules into an unsigned iPhoneOS ARM64 IPA with Dynarmic disabled. The app requires iOS 16.3 for Vulkan-Hpp’s libc++ formatting APIs; the separate AOT library still targets iOS 15.0.

The downloaded IPA matched its Actions SHA-256: `07fdb8d86c277273c34ccda5091dcb7193b3621a06e73ed740d9991285d2139d`. The [IPA verifier](../ci/verify-ios-app.py) checked the packaged executable’s device platform, minimum OS and absence of a signature, matched its hash to the inspected executable, checked the three resource trees were populated, and verified nine initializer symbols and system-only dynamic dependencies. The [app workflow](../.github/workflows/ios-app.yml) uses the same checksum-pinned private inputs; the updated build script runs the verifier after packaging.

[GitHub Actions run 44756882454](https://github.com/ACGNnsj/gakuen-k-recomp/actions/runs/44756882454), commit `d7a15efd82b3ec2e095dddc9d601c57fd2887a61`, passed the strengthened post-packaging gate and its negative fixtures. This gate parses the IPA’s Mach-O directly to reject simulator platforms, signatures and mismatched minimum OS versions. The runner reported IPA SHA-256 `f112294eaf27c07622b23578ca6e65ce097b6076bd8829b4a71f7788c73f98a4`.

The frontend reads assets from the bundle, uses app preferences for configuration and logs, and defaults the emulated filesystem to Documents. The base IPA requires game and firmware data separately; the local integrated IPA described below bundles those inputs. **Hypothesis:** the runtime will execute correctly on a signed device. Startup, graphics, audio, input and save/load have not been verified on iPhone.

## Local integrated IPA (2026-11-21)

[Run 44856073843](https://github.com/ACGNnsj/gakuen-k-recomp/actions/runs/44856073843), commit `a46e0e1e77cd54f539ad3bcaf419e088e89a1397`, passed seven compiled installer behavior tests on macOS and built the real iPhoneOS application. Its downloaded base IPA SHA-256 is `61a5c1bfd4a6550a49b7d92c4d71c6ae0f155a0d5628535db183c4ded84d29bc`.

The local integrated package adds 360 files (1,641,961,258 bytes) from the verified installation: `os0`, `sa0`, `ux0/app/PCSG00654` and `ux0/license/PCSG00654`. All `ux0/user` data is excluded. These game, firmware and license files stay outside Git and CI. The frontend seeds `Documents/fs` from the app bundle before initializing the emulated environment, skips existing regular files, and publishes each new file only after its temporary copy completes. Copy errors stop startup and allow retry on a later launch.

The unsigned integrated IPA is 1,458,509,091 bytes, SHA-256 `9362d9f937d4a2272963975392642678b3b1ff91678e36d5e4542f7e68ff4d33`. The final IPA passed the device ARM64/iOS 16.3/unsigned gate, ZIP CRC checks, exact added-member selection, and SHA-256 comparison of every bundled file against the local source. Every original app member remained byte-identical to the downloaded base. This establishes package integrity and host-tested installer behavior; it does not establish iPhone runtime behavior. Signing is still required before installation. First-launch copying retains a second copy of the bundled data, so allow at least 5 GB free for signing, installation and initialization.
