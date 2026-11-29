# 10 — AOT stall bisect (2026-11-15 night)

Method: RECOMP_BISECT=ON eboot-only DLL (5.3MB) in %TEMP%/gkbisect; SSD_AOT_RANGE=lo-hi hex end-exclusive single interval; 25-50s per run, FPS read from window title; user play session pid 41152 untouched.
Toolchain: vita-recomp-kit HEAD b9a721b, fork games a32f1c4+3 local patches (fuzzy-param, RESUME/RANGE env, aot-reserve-fix).

## Results (all stalls = 0 FPS (0 ms) 0x0 + log ends missing_native_code 0x80312CC8 t9 sysmodule-range, 0x80317870 t10 libc-range, then silence)

- full AOT (2684 fns): STALL
- 81000000-8103c9bc (1395): STALL; Q1 81000000-8101e4de: STALL; 1/32 81000000-8100f26f (438): STALL; 1/16 81000000-81007937 (239): STALL
- 81000000-81003c9b: STALL; 81000000-81001e4d (77): STALL; 81000000-81000f26 (34): STALL; 81000000-81000793 (3): STALL
- 81000000-810003c9 (2): STALL; 81000000-810001e4 (2): STALL; 81000000-810000f2 (2): STALL; 81000000-81000079 (1): STALL
- 81000000-81000001 (1): STALL => culprit #1 = entry 0x81000000, table {0x81000001u,138u,f_81000000}
- complement 81000080-81079378 (2682 native): STALL => more than one culprit
- rest bisect 81000080-8103c9fc (1395) > 8101e4be (811) > 8100f26f (437) > 81007974 (239) > 81003cfa (142) > 81001ebd (77) > 81000f9c (36) > 8100080e (3): ALL STALL
- 81000080-81000447 (1): STALL => culprit #2 in [81000080,81000447); narrowed to [81000080,8100008e), 14-byte window
- table: {0x8100008bu,1456u,f_8100008a} => culprit #2 = 0x8100008A (1456B); 81000080-81000081 leaves 0 + 59 FPS (apparatus control)
- everything-after-#2 81000640-81079378: STALL => culprit #3+ exists at addr >= 0x81000640
- last function solo 81079378-81079379 (1, table {0x81079379u,200u,f_81079378}): STALL
- controls: empty RANGE 0-1 => 59 FPS; SSD_AOT_RESUME=0 full AOT => still STALL (resume path ruled out)

## Code facts (no speculation beyond this)

- aot_lookup = exact map find (aot.cpp:428-436); checked() runs verify() on first hit. Verify must PASS in stall runs (else fallback JIT would run the game).
- RANGE predicate: r.first <= a && a < r.second on addr&~1 (aot.cpp:233-236).
- Entry generated code (bucket_000.cpp:7): movw/movt pair at 81000006/8100000a builds fp=0x8107B278 via thumb_mov_imm16(addr) runtime reads; then ldr.w r3,[fp].
- g_patched includes 0x81000006,0x8100000a (inside entry) and dense pairs through the early region into 0x810010c2+ (import slots, normal).
- Recompile clean: 2684 fns, fallback {} — no missing code; miscompile/handoff bug, not coverage.

## For upstream (vita-recomp-kit or fork)

Signature: any single native function (entry 0x81000000, 0x8100008A, even last 0x81079378) stalls boot at 0 FPS; empty native set runs 59 FPS; JIT-only build fully playable.
Artefacts: table.cpp entries above; bucket_000.cpp:7-110; log tail missing_native_code pair; DLL staged at out-of-tree bisect dir (never committed).
Open: original-bytes disasm of entry vs generated sequence; SSD_AOT_DUMP mem-vs-ELF diff; whether patched movw/movt immediates diverge between codegen-time and runtime reads.

## Workaround status

The Thumb-bit fix was verified with all six AOT modules and JIT fallback. Set `[recompiled] jit = true` or `SSD_AOT_NATIVE=0` for this configuration. The historical Results section above remains void. The fix merged upstream in [PR #1](https://github.com/vita-recomps/vita-recomp-kit/pull/1) as `fa9ea7155dc7025579f36a870a428175b21e6fcb`.

## CORRECTION 2026-11-18: all bisect stalls above are VOID (config artifact)

The stall signature (0 FPS, log ends at missing_native_code 0x80312CC8/0x80317870) was NOT caused by the entry/0x8A/last functions. The bisect harness installed ONLY the eboot DLL (SSD_AOT=eboot) while the game needs sysmodule+libc+libfios2 native lookups during early boot; with those modules absent/verify-failing, missing_native_code fires and the stall follows. Proof: eboot-only+native=0 on the SAME DLL runs 60 FPS to menu/movie (native entries 3239, 13k HLE calls), and a patched full-6-module set progresses past boot into native execution. Every "culprit" conclusion above, including the 14-byte-window #2, is therefore an artifact of the partial-DLL setup, not a codegen defect. The bisect DLL/RANGE apparatus is retired; do not cite this file's Results section.

## Root cause confirmed: Thumb-mode bit dropped on unsupported fallback

Before the fix, the generated fallback for Thumb `uqsub8` in libc `f_8032b220` passed `0x8032b238`. The dispatcher cleared Thumb mode and the JIT tried to decode the next instruction as ARM, repeatedly logging `Unimplemented instruction at 0x8032B23C, Thumb: false`. The three affected sites are the unsupported instruction in `semantics.py` and the jump-table default and trap in `emit.py`. Each now passes the PC with bit 0 set in Thumb mode. The baseline regression failed at all three Thumb sites and the patched code passed all six ARM and Thumb checks.

Also 2026-11-18: VS updated 14.51.36231 -> 14.52.37025 (kit 3975d52); build bats must set VCToolsVersion=14.52.37025 and any build dir configured under the old toolchain needs its CMakeCache wiped.

## Runtime verification

- Six AOT modules with JIT fallback reached the opening movie, title, mode select, new game, dialogue and hallway. The gameplay sample counted 7.88B native instructions (97.1%) and 188,839 resume hits.
- Sampled after the opening movie finished, title and mode select measured 60/60 FPS with AOT + JIT, 60/60 FPS with pure JIT and 60/61 FPS with AOT + JIT and resume disabled. The earlier 30 FPS sample was taken during the 29.97 FPS opening movie. These window-title samples measure the observed scenes only.
- Generated resume keys carry the Thumb bit and the dispatcher looks up the same mode-tagged address. The controlled run counted 4,970 resume hits with resume enabled and zero with it disabled. The counter pools return and orphan-entry hits.
- Before the UQSUB8 implementation, NativeCPU with JIT disabled stopped at that instruction. The fallback passed `0x8032B239` with Thumb mode intact, then NativeCPU reported missing native code at `0x8032B238`. The later [nine-module native verification](11-native-ios-preflight.md) supersedes this limitation for the tested opening sequence.
- In a separate Windows test copy initialized without prior saves, saving to slot 1 changed the slot payload. After restarting the executable, Continue loaded that slot and restored the same Chinese prologue dialogue; confirming again advanced to the next line. This checks one local save slot, not Vita save import/export.
- A fresh Windows launch of the rebuilt Gakuen K profile, with no existing INI or `SSD_AOT*` overrides, generated `enabled = true` and `jit = true`. The log listed six modules and reported `CPU: JIT with native code`. Existing explicit INI settings still take precedence.
