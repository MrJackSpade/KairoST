# Source import policy

[← KairoST](../README.md)

This repository is independent. Its only Git remote is `origin`, pointing to this project's repository. The first-party Kairo frontend is pinned at `shared/` as a submodule. Do not add an `upstream` remote, fork relationship, other submodule, subtree sync, or automated upstream merge. Third-party source is copied in as pinned snapshots under `third_party/`.

## Hatari snapshot

`third_party/hatari/` holds [Hatari](https://www.hatari-emu.org/) 2.6.1.

| | |
| --- | --- |
| Release | `v2.6.1`, tag commit `6a8e26d69fb32d61efd398dc1ad9a77122400034` (2025-08-15) |
| Archive | <https://codeload.github.com/hatari/hatari/tar.gz/refs/tags/v2.6.1> |
| Archive SHA-256 | `75f09c8deddb511b8c1574b84c507743097db9abc6edbb078f942efa8677547e` |
| Imported | 2026-10-22 |

The archive was copied whole except for:

- `tests/`: Hatari's test suite, which includes prebuilt Atari test programs.
- `ci/` and `.gitlab-ci.yml`: Hatari's CI scripts.
- `src/cpu/uae/types.h`, `src/cpu/uae/attributes.h` and `src/cpu/uae/vm.h`: three small headers from FS-UAE whose notices say "GNU General Public License version 2" without "or later". KairoST's own headers in `core/kairo/uae/` define the same type and attribute names (`vm.h` declares nothing: Hatari's build uses none of its functions), so no file under a version-2-only notice is built. `tools/generate_cpu.py` builds Hatari's code generators with them too, and their output is unchanged.
- The nested `.gitignore` files, removed so every copied file is tracked.

Hatari generates its CPU core's instruction handlers at build time with two host tools (`build68k` and `gencpu`). `tools/generate_cpu.py` runs them and keeps their output in `core/generated/cpu/`, so no build needs a host compiler; `--check` regenerates the files and compares.

## EmuTOS

| | |
| --- | --- |
| Source (`third_party/emutos/`) | `VERSION_1_4`, tag commit `978e37569bff95841e42675d11fcc6799aad8483` (2025-06-07), <https://codeload.github.com/emutos/emutos/tar.gz/refs/tags/VERSION_1_4>, SHA-256 `654691678cd7617652dc30276642ddf2868658a4e4c3d68e8cc423975eaa95c3` |
| ROM image (`third_party/emutos-1024k/`) | The EmuTOS team's 1.4 release build `emutos-1024k-1.4.zip`, <https://sourceforge.net/projects/emutos/files/emutos/1.4/>, SHA-256 `dc9fbef6455a24ee8955cccd565588c718ba675fd54bc5a749003ac4bbd7f7e1` |
| Imported | 2026-10-22 |

The app ships `etos1024k.img`, the EmuTOS build for Hatari with every model and language. The source snapshot is the source of that build; it was copied whole except for `.github/` and the nested `.gitignore` files. The release archive was copied whole.

## Libraries Hatari needs

Hatari links zlib and SDL2. zlib 1.3.2 comes from the shared frontend (`shared/third_party/zlib/`, built by `shared/cmake/KairoLibraries.cmake`). SDL2 is a pinned release copied into `third_party/`, built by `core/deps.cmake`.

| Library | Release | Archive | Archive SHA-256 | Released |
| --- | --- | --- | --- | --- |
| SDL2 (`sdl2/`) | 2.32.10 | GitHub release `release-2.32.10` of `libsdl-org/SDL`, `SDL2-2.32.10.tar.gz` | `5f5993c530f084535c65a6879e9b26ad441169b3e25d789d83287040a9ca5165` | 2025-09-01 |

It was imported on 2026-10-22, from the same archive as KairoMSX's (the hashes match). The archive was copied whole except for files no KairoST build uses:

- SDL2: the IDE projects (`VisualC*/`, `Xcode*/`), `acinclude/`, `android-project*/`, `docs/`, `mingw/`, `test/`, `visualtest/` and `wayland-protocols/`.
- Nested Git files (`.gitignore`, `.git-hash` and similar), so every copied file is tracked.

## Local changes

`shared/tools/local_patches.py .` makes these changes, listed in `tools/patches.py`, to the snapshots, and checks they are in place (`--check`, in CI for every app). Each replaces text that occurs exactly once.

| Change | File | What and why |
| --- | --- | --- |
| `hatari-emutos-welcome` | `hatari/src/tos.c` | With Hatari's fast boot (KairoST's Skip memory check), EmuTOS 1.4 1024k's 3-second welcome screen on a first boot is skipped: the two `addi.l #600,d4` that compute its end in `initinfo()` add 0, as `INITINFO_DURATION 0` would build EmuTOS. Only an image with exactly those instructions there is patched. KairoST#5. |
| `hatari-temp-file` | `hatari/src/file.c` | On Android, `File_OpenTempFile` makes its file with `Kairo_OpenTempFile` (`core/kairo/main.c`) in the machine's home, unlinked at once, in place of `tmpfile()`, which Bionic makes in `/data/local/tmp`, where an app cannot write: without it Hatari could not write the virtual desktop INF file that starts a game's Startup program (KairoST#96). |
| `hatari-midi-out` | `hatari/src/midi.c` | Every byte the guest writes to the MIDI ACIA's data register goes to `Kairo_MidiOutByte` (`core/kairo/main.c`), which hands it to the app when the game's MIDI out is the MIDI port (KairoST#93), before Hatari's own MIDI output, which stays off. The ACIA runs as before, so the guest sees the same machine either way. |
| `hatari-fdc-motor` | `hatari/src/fdc.c`, `includes/fdc.h` | Adds `FDC_DiskTurning()`: the WD1772's motor-on status bit, which Hatari keeps to itself, with a disk in the selected drive (an empty drive gives no index pulses, so the bit stays set after an access to it). KairoST runs a game's boot at full speed until its first floppy load is over (the motor has run and stopped), and a load at full speed. |
| `hatari-stop-skip` | `hatari/src/cpu/newcpu.c` | While the 68000 waits in STOP with no interrupt it would take, the cycle-exact core runs STOP every 4 cycles until the next event; the time up to the last 4-cycle step before that event is added at once. Only events (and the host's input, which arrives in one) can end such a wait, so the machine runs the same frames cycle for cycle (verified by frame hashes over 46 game runs); games that wait for the VBL in STOP run up to half as fast again on the host. KairoST#15. |
| `hatari-stx-empty-track` | `hatari/src/floppy_stx.c` | A track an STX image records with no data (an unformatted track, as some copy protections leave) gives the standard track length, as a track missing from the image does: the drive still spins it in one revolution. Its size of 0 made the index pulse setup divide by zero, which crashed the core on x86 (Leonardo, 1989) and gave a wrong pulse time on ARM. |
| `hatari-single-lines` | `hatari/src/screen.c`, `includes/screen.h` | With `bScreenSingleLines` (set by KairoST), ST low and medium resolution screens, which Hatari draws with every line doubled, are one host line per ST line: the surface is half as tall and the line copy is skipped; `bScreenLinesHalved` says so for the current screen, and the frame host repeats each line exactly (shared `MachineCore::line_repeat`, Kairo#50). |
| `hatari-snapshot-failed` | `hatari/src/memorySnapShot.c`, `includes/memorySnapShot.h` | Adds `MemorySnapShot_Failed()`, whether the last save or restore failed, which Hatari otherwise keeps to itself. Hatari does both at the end of a CPU instruction, after the request returns. |
| `hatari-snapshot-random` | `hatari/src/utils.c`, `includes/utils.h`, `memorySnapShot.c` | `Hatari_rand` draws from Hatari's own generator (xorshift64, seeded by `Hatari_srand`) in place of the C library's `rand()`, and a memory snapshot holds its state. Hatari draws random numbers for the FDC's index pulse and unreadable bytes, the IKBD's reply delays and MFP jitter; with `rand()` a restored machine drew the numbers that followed the last draw before the restore, so a state saved during a disk load replayed apart from the saved run. KairoST's snapshots carry their own version string (`KST.1`, the same 6 bytes as Hatari's); a snapshot with Hatari's `2.6.1`, as every KairoST release before saved, restores as before, without the generator's state. KairoST#98. |
| `hatari-snapshot-fdc-drives` | `hatari/src/fdc.c`, `includes/fdc.h`, `floppy.c` | A snapshot restore puts the FDC back, then ejects both drives and inserts each saved disk again (`Floppy_MemorySnapShot_Capture`); the eject and insert reset the FDC drives' restored state: the index pulse's time (a new random rotation while the motor runs, or none), whether a disk is in and the disk-change signal. The floppy restore keeps the drives' restored state and puts it back after inserting the disks, so a state saved while the motor ran reads its sectors when the saved run did. KairoST#98. |
| `hatari-state-paths` | `hatari/src/memorySnapShot.c`, `includes/memorySnapShot.h`, `floppy.c`, `configuration.c` | Adds `MemorySnapShot_StorePath`, which stores a file path and on a restore puts it where that file is now (`kairo_state_path`, which the Hatari library asks its host through `KairoStHost.state_path`; the host answers with the shared frontend's `kairo/state_paths.h`), failing the restore when it does not fit. The floppy, hard disk directory and image, and cartridge paths a snapshot records use it, so a state finds a working copy that has another name since it was saved (named by its game's path since v1.4.1, by a hash before). |
| `sdl-android-sources` | `sdl2/CMakeLists.txt` | Leaves SDL's bridge to its own Java classes (`src/core/android`) out of Android builds with `SDL_KAIRO_NO_JAVA`, and adds the NDK's `cpufeatures` only to 32-bit ARM builds, the only ones whose code calls it. |
| `sdl-android-video` | `sdl2/CMakeLists.txt` | Without SDL's Java side, Android builds have only SDL's dummy video driver, whose window surface Hatari draws into. |
| `sdl-dummy-rgba` | `sdl2/src/video/dummy/SDL_nullframebuffer.c` | The dummy video driver's window surface, which Hatari draws into, holds R, G, B, A bytes (`SDL_PIXELFORMAT_ABGR8888`) instead of XRGB, the order the frame host shows: Hatari maps its colours through the surface's format, so the picture is the same and the machine hands it on without converting each pixel. KairoST#23. |
| `sdl-no-java` | `sdl2/src/SDL.c`, `stdlib/SDL_getenv.c`, `file/SDL_rwops.c`, `thread/pthread/SDL_systhread.c`, `video/SDL_video.c`, `joystick/SDL_gamecontroller.c` | With `SDL_KAIRO_NO_JAVA`, the rest of SDL takes its non-Android paths where it would call that bridge, as in KairoMSX. In a Kairo app the frontend owns the Java side and `JNI_OnLoad`. |

The rest of KairoST's replacements need no change to Hatari. Hatari is built as a shared library of
its own, which the machine loads afresh for every game, so no Hatari state outlives a machine. `core/CMakeLists.txt` builds Hatari without its `main.c`, `audio.c` and halt dialog (`gui-sdl/dlgHalt.c`) and compiles KairoST's files in their place (`core/kairo/`): Hatari runs on its own thread and hands each frame to the host, the host takes the mixed sound, and a CPU halt ends the machine with an error. Hatari runs headless on SDL's dummy video driver, which its own `screen.c` supports. A game that is a program runs as Hatari runs one given on its command line: its folder becomes the GEMDOS hard disk C and TOS starts it from the virtual `DESKTOP.INF`; a floppy that does not boot and holds a single program starts it the same way from drive A. Alert boxes go through Hatari's `ALERT_HOOKS`, the hooks its macOS build uses, to `core/kairo/alert_hooks.c`.
