# gakuen-k

A native PC port of **Gakuen K -Wonderful School Days- V Edition** (PS Vita, PCSG00654) by static recompilation, built from the player\u0027s own dump. Follows the ss-delta (Vita3K fork) pattern per PSV map decision: default fork, self HLE only if needed.

> This repository contains *no* game data, *no* firmware and *no* code derived from the game. You bring your own dump; everything game-derived is generated locally.

## Status

Windows NativeCPU has reached the opening movie, title, Chinese prologue and hallway using nine AOT modules with JIT disabled. One local save slot survived an executable restart and restored the same dialogue; confirming advanced to the next line. This is a tested opening sequence, not a full-game compatibility claim.

Nine-module static linking and registration are also implemented. A Windows build with the JIT implementation omitted played the movie and Chinese opening dialogue without AOT DLLs, then saved and restored a local slot after restarting. GitHub Actions built the full Vita3K runtime as an unsigned iPhoneOS ARM64 IPA targeting iOS 16.3 or later. Signing, user-supplied game and firmware files, and device testing remain necessary. See [native execution and iOS build evidence](docs/11-native-ios-preflight.md).
