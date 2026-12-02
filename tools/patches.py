"""KairoST's local changes to the third-party snapshots in third_party/, which
shared/tools/local_patches.py applies and checks. docs/source-import.md describes each change."""
from pathlib import Path

# Hatari saves and restores the machine at the end of a CPU instruction, after the request
# (MemorySnapShot_Capture/Restore), and keeps whether it failed to itself. KairoST asks for it.
HATARI_SNAPSHOT_FAILED = [
    ('hatari/src/includes/memorySnapShot.h',
     'extern void MemorySnapShot_Restore_Do(void);\n',
     'extern void MemorySnapShot_Restore_Do(void);\n'
     'extern bool MemorySnapShot_Failed(void); /* KairoST: whether the last save or restore failed */\n'),
    ('hatari/src/memorySnapShot.c',
     'void MemorySnapShot_Restore_Do(void)\n{\n',
     '/* KairoST: whether the last save or restore failed. */\n'
     'bool MemorySnapShot_Failed(void)\n{\n\treturn bCaptureError;\n}\n\n'
     'void MemorySnapShot_Restore_Do(void)\n{\n'),
]

# Hatari records the files a machine uses (floppy, hard disk directory and images, cartridge) by
# path in a snapshot and uses those paths after a restore: it reopens the hard disks and writes a
# changed floppy back to its file. A game's working copy can have another name since the snapshot
# was saved (named by the game's path since v1.4.1, by a hash before), so each such path is stored
# through MemorySnapShot_StorePath, which on a restore puts it where the file is now, through the
# shared frontend's kairo_state_path (kairo/state_paths.h).
def _store_path(field):
    return (f'MemorySnapShot_Store({field}, sizeof({field}));\n',
            f'MemorySnapShot_StorePath({field}, sizeof({field})); /* KairoST */\n')

HATARI_STATE_PATHS = [
    ('hatari/src/includes/memorySnapShot.h',
     'extern void MemorySnapShot_Store(void *pData, int Size);\n',
     'extern void MemorySnapShot_Store(void *pData, int Size);\n'
     'extern void MemorySnapShot_StorePath(char *pPath, int Size); /* KairoST: a file path, where it is now on restore */\n'),
    ('hatari/src/memorySnapShot.c',
     'void MemorySnapShot_Store(void *pData, int Size)\n{\n',
     '/* KairoST: where a file a snapshot names is now (shared kairo/state_paths.h). */\n'
     'extern const char *kairo_state_path(const char *recorded);\n\n'
     '/* KairoST: stores a file path; restored, it is where that file is now, or the restore fails\n'
     ' * when that path does not fit. */\n'
     'void MemorySnapShot_StorePath(char *pPath, int Size)\n{\n'
     '\tconst char *now;\n\n'
     '\tMemorySnapShot_Store(pPath, Size);\n'
     '\tif (bCaptureSave || bCaptureError)\n\t\treturn;\n'
     '\tnow = kairo_state_path(pPath);\n'
     '\tif (now == pPath)\n\t\treturn;\n'
     '\tif (strlen(now) >= (size_t)Size)\n\t{\n\t\tbCaptureError = true;\n\t\treturn;\n\t}\n'
     '\tstrcpy(pPath, now);\n}\n\n'
     'void MemorySnapShot_Store(void *pData, int Size)\n{\n'),
    ('hatari/src/memorySnapShot.c', '#include <errno.h>\n', '#include <errno.h>\n#include <string.h> /* KairoST */\n'),
    ('hatari/src/floppy.c',) + _store_path('EmulationDrives[i].sFileName'),
    ('hatari/src/configuration.c',) + _store_path('ConfigureParams.Rom.szCartridgeImageFileName'),
    ('hatari/src/configuration.c',
     'MemorySnapShot_Store(&ConfigureParams.DiskImage.szDiskFileName[0], sizeof(ConfigureParams.DiskImage.szDiskFileName[0]));\n',
     'MemorySnapShot_StorePath(ConfigureParams.DiskImage.szDiskFileName[0], sizeof(ConfigureParams.DiskImage.szDiskFileName[0])); /* KairoST */\n'),
    ('hatari/src/configuration.c',
     'MemorySnapShot_Store(&ConfigureParams.DiskImage.szDiskFileName[1], sizeof(ConfigureParams.DiskImage.szDiskFileName[1]));\n',
     'MemorySnapShot_StorePath(ConfigureParams.DiskImage.szDiskFileName[1], sizeof(ConfigureParams.DiskImage.szDiskFileName[1])); /* KairoST */\n'),
    ('hatari/src/configuration.c',) + _store_path('ConfigureParams.HardDisk.szHardDiskDirectories[DRIVE_C]'),
    ('hatari/src/configuration.c',) + _store_path('ConfigureParams.Acsi[i].sDeviceFile'),
    ('hatari/src/configuration.c',) + _store_path('ConfigureParams.Scsi[i].sDeviceFile'),
    ('hatari/src/configuration.c',) + _store_path('ConfigureParams.Ide[i].sDeviceFile'),
]

# EmuTOS 1.4 (the 1024k image KairoST ships) holds its welcome screen for 3 seconds on a first boot
# (INITINFO_DURATION, bios/initinfo.c), before it boots the floppy. With Hatari's fast boot (KairoST's
# Skip memory check), the hold is skipped: both places initinfo() computes its end time
# (addi.l #600,d4: 3 s of 200 Hz ticks) add 0 instead, as INITINFO_DURATION 0 would build it. Only an
# image with exactly those instructions there is patched, as Hatari checks its own TOS patches.
HATARI_EMUTOS_WELCOME = [
    ('hatari/src/tos.c',
     '\nstatic void TOS_FixRom(uint32_t *logopatch_addr)\n',
     '\n/* KairoST: EmuTOS 1.4 1024k\'s welcome screen hold, skipped with fast boot (tools/local_patches.py). */\n'
     'static void TOS_FixEmuTosWelcome(void)\n{\n'
     '\tstatic const uint32_t holds[] = { 0xE0D810, 0xE0D8E8 };\t/* addi.l #600,d4 */\n'
     '\tint i;\n\n'
     '\tfor (i = 0; i < 2; i++)\n'
     '\t\tif (STMemory_ReadWord(holds[i]) != 0x0684 || STMemory_ReadLong(holds[i] + 2) != 600)\n'
     '\t\t\treturn;\t/* another EmuTOS build */\n'
     '\tfor (i = 0; i < 2; i++)\n'
     '\t\tmemset(&RomMem[holds[i] + 2], 0, 4);\n'
     '\tLog_Printf(LOG_DEBUG, "Skipped the EmuTOS welcome screen hold.\\n");\n}\n\n'
     'static void TOS_FixRom(uint32_t *logopatch_addr)\n'),
    ('hatari/src/tos.c',
     '\t\tLog_Printf(LOG_DEBUG, "Skipped TOS patches.\\n");\n\t}\n',
     '\t\tLog_Printf(LOG_DEBUG, "Skipped TOS patches.\\n");\n\t}\n'
     '\tif (bIsEmuTOS && !bRamTosImage && ConfigureParams.System.bFastBoot)\n'
     '\t\tTOS_FixEmuTosWelcome();\t/* KairoST */\n'),
]

# The dummy video driver's window surface, which Hatari draws into (KairoST runs headless), in the
# byte order the frame host shows (R, G, B, A in memory: SDL_PIXELFORMAT_ABGR8888) instead of XRGB:
# Hatari maps its colours through the surface's format, so the picture is the same, and the machine
# hands it on without converting every pixel of every frame (KairoST#23).
SDL_DUMMY_RGBA = [
    ('sdl2/src/video/dummy/SDL_nullframebuffer.c',
     '    const Uint32 surface_format = SDL_PIXELFORMAT_RGB888;\n',
     '    const Uint32 surface_format = SDL_PIXELFORMAT_ABGR8888; /* KairoST: R, G, B, A bytes, as the frame host shows them */\n'),
]

# Hatari draws ST low resolution doubled both ways and medium resolution doubled vertically,
# copying every converted line to the line below it. KairoST's host repeats lines itself, exactly
# (shared MachineCore::line_repeat, Kairo#50), so with bScreenSingleLines set such a screen is one
# host line per ST line: the surface is half as tall and the line copy is skipped. bScreenLinesHalved
# tells whether the current screen is (not for monochrome, TT or Falcon screens, which are not
# doubled).
HATARI_SINGLE_LINES = [
    ('hatari/src/includes/screen.h',
     'extern int nScreenZoomX, nScreenZoomY;\n',
     'extern int nScreenZoomX, nScreenZoomY;\n'
     'extern bool bScreenSingleLines;\t/* KairoST: keep doubled ST screens at one line per ST line */\n'
     'extern bool bScreenLinesHalved;\t/* KairoST: the current screen is (each line stands for two) */\n'),
    ('hatari/src/screen.c',
     'int nScreenZoomX, nScreenZoomY;             /* Zooming factors, used for scaling mouse motions */\n',
     'int nScreenZoomX, nScreenZoomY;             /* Zooming factors, used for scaling mouse motions */\n'
     'bool bScreenSingleLines;                    /* KairoST: keep doubled ST screens at one line per ST line */\n'
     'bool bScreenLinesHalved;                    /* KairoST: the current screen is */\n'),
    ('hatari/src/screen.c',
     '\tScreen_SetSTScreenOffsets();  \n\tHeight += Statusbar_SetHeight(Width, Height);\n',
     '\t/* KairoST: one host line per ST line; the host repeats each line */\n'
     '\tbScreenLinesHalved = bScreenSingleLines && (STRes == ST_MEDIUM_RES || (STRes == ST_LOW_RES && bDoubleLowRes));\n'
     '\tif (bScreenLinesHalved)\n\t\tHeight /= 2;\n'
     '\tScreen_SetSTScreenOffsets();  \n\tHeight += Statusbar_SetHeight(Width, Height);\n'),
    ('hatari/src/screen.c',
     '\tnext = line + fmt_size;\n\t/* copy as-is */\n',
     '\tif (bScreenLinesHalved)\n\t\treturn line + fmt_size;\t/* KairoST: the host repeats the line */\n'
     '\tnext = line + fmt_size;\n\t/* copy as-is */\n'),
    ('hatari/src/screen.c',
     'void Screen_SetGenConvSize(int width, int height, bool bForceChange)\n{\n',
     'void Screen_SetGenConvSize(int width, int height, bool bForceChange)\n{\n'
     '\tbScreenLinesHalved = false;\t/* KairoST: these screens are not doubled */\n'),
]

# While the 68000 waits in STOP with no interrupt it would take, the cycle-exact core runs STOP again
# every 4 cycles (opcode, IPL fetch, interrupt check, cycle accounting) until the next event (an
# HBL, a timer) raises one: a quarter of the frame in games that wait for the VBL this way
# (KairoST#15). Nothing but events can change that wait (every interrupt source, and the host's
# input, comes from an event handler), so the time up to the last 4-cycle step before the next
# event is added at once; that step and the event run as before, so the machine runs the same
# frames, cycle for cycle. Only for the 8 MHz 68000 with no trace and no special state pending
# (SPCFLAG_CHECK, which stays set in a stopped CPU, does nothing in Hatari's build of the core).
HATARI_STOP_SKIP = [
    ('hatari/src/cpu/newcpu.c',
     '\t\t\t\t\tcputrace.readcounter = cputrace.writecounter = 0;\n\t\t\t\t}\n\n#ifndef WINUAE_FOR_HATARI\n'
     '\t\t\t\tif (inputrecord_debug & 4) {\n\t\t\t\t\tif (input_record > 0)\n\t\t\t\t\t\tinprec_recorddebug_cpu (1);\n'
     '\t\t\t\t\telse if (input_play > 0)\n\t\t\t\t\t\tinprec_playdebug_cpu (1);\n\t\t\t\t}\n#endif\n\n'
     '#ifdef WINUAE_FOR_HATARI\n\t\t\t\tcurrcycle = 0;\n#endif\n',
     '\t\t\t\t\tcputrace.readcounter = cputrace.writecounter = 0;\n\t\t\t\t}\n\n#ifndef WINUAE_FOR_HATARI\n'
     '\t\t\t\tif (inputrecord_debug & 4) {\n\t\t\t\t\tif (input_record > 0)\n\t\t\t\t\t\tinprec_recorddebug_cpu (1);\n'
     '\t\t\t\t\telse if (input_play > 0)\n\t\t\t\t\t\tinprec_playdebug_cpu (1);\n\t\t\t\t}\n#endif\n\n'
     '#ifdef WINUAE_FOR_HATARI\n\t\t\t\tcurrcycle = 0;\n'
     '\t\t\t\t/* KairoST: a STOP that no interrupt can end before the next event skips to the last\n'
     '\t\t\t\t * 4-cycle step before it (tools/local_patches.py HATARI_STOP_SKIP). */\n'
     '\t\t\t\tif (r->stopped == 1 && !(r->spcflags & ~SPCFLAG_CHECK) && !r->t1 && !r->t0 && !cpu_tracer && nCpuFreqShift == 0\n'
     '\t\t\t\t    && !MFP_UpdateNeeded && r->ipl_pin <= r->intmask && r->ipl_pin_p <= r->intmask\n'
     '\t\t\t\t    && r->ipl[0] <= r->intmask && r->ipl[1] <= r->intmask && intlev() <= r->intmask)\n'
     '\t\t\t\t{\n'
     '\t\t\t\t\tuint64_t now = CyclesGlobalClockCounter;\n'
     '\t\t\t\t\tuint64_t next = CycInt_ActiveInt_Cycles >> CYCINT_SHIFT;\n'
     '\t\t\t\t\tif (next > now + 8)\n'
     '\t\t\t\t\t\tM68000_AddCycles_CE((int)((next - now - 5) & ~(uint64_t)3));\n'
     '\t\t\t\t}\n'
     '#endif\n'),
]

# A track an STX image records with no data (an unformatted track some copy protections leave)
# has size 0, so one revolution took 0 cycles and the index pulse setup divided by it: a crash on
# x86, a wrong pulse time on ARM. The drive still spins it in one revolution, as a missing track.
HATARI_STX_EMPTY_TRACK = [
    ('hatari/src/floppy_stx.c',
     '\tif ( pStxTrack == NULL )\n'
     '\t\tTrackSize =  FDC_TRACK_BYTES_STANDARD;\t\t\t/* Use a standard track length is track is not available */\n',
     '\tif ( pStxTrack == NULL || ( pStxTrack->pTrackImageData ? pStxTrack->TrackImageSize : pStxTrack->MFMSize ) == 0 )\n'
     '\t\tTrackSize =  FDC_TRACK_BYTES_STANDARD;\t\t\t/* Use a standard track length is track is not available */'
     '\t/* KairoST: or empty */\n'),
]

# Whether the WD1772's motor turns a disk: its motor-on status bit (set when a command starts and
# cleared after the drive has idled for nine revolutions) with a disk in the selected drive, as an
# empty drive gives no index pulses and leaves the bit set. KairoST runs a game's boot at full speed
# until its first floppy load is over, and a load at full speed (kairo/main.c), and reads it each
# frame; Hatari keeps it to itself.
HATARI_FDC_MOTOR = [
    ('hatari/src/includes/fdc.h',
     'extern void\tFDC_Drive_Set_BusyLed ( uint8_t SR );\n',
     'extern void\tFDC_Drive_Set_BusyLed ( uint8_t SR );\n'
     'extern bool\tFDC_DiskTurning ( void );\t/* KairoST: the motor turns a disk */\n'),
    ('hatari/src/fdc.c',
     'void\tFDC_Drive_Set_BusyLed ( uint8_t STR )\n{\n',
     '/* KairoST: whether the motor turns a disk: the motor-on status bit is set and the selected\n'
     ' * drive holds one. An empty drive gives no index pulses, so the bit stays set after an access\n'
     ' * to it until another command. */\n'
     'bool\tFDC_DiskTurning ( void )\n{\n'
     '\treturn ( FDC.STR & FDC_STR_BIT_MOTOR_ON ) != 0 && FDC.DriveSelSignal >= 0\n'
     '\t\t&& EmulationDrives[ FDC.DriveSelSignal ].bDiskInserted;\n}\n\n\n'
     'void\tFDC_Drive_Set_BusyLed ( uint8_t STR )\n{\n'),
]

# SDL's Android sources: its bridge to its own Java classes, left out with SDL_KAIRO_NO_JAVA (see
# SDL_NO_JAVA), and the NDK's cpufeatures, which SDL only calls for 32-bit ARM's NEON check
# (src/cpuinfo/SDL_cpuinfo.c), so arm64 builds leave it out.
SDL_ANDROID_SOURCES = [
    ('sdl2/CMakeLists.txt',
     '''  list(APPEND SOURCE_FILES ${ANDROID_CORE_SOURCES} ${ANDROID_NDK}/sources/android/cpufeatures/cpu-features.c)
  set_property(SOURCE "${ANDROID_NDK}/sources/android/cpufeatures/cpu-features.c" APPEND_STRING PROPERTY COMPILE_FLAGS " -Wno-declaration-after-statement")
''',
     '''  if(NOT SDL_KAIRO_NO_JAVA) # KairoST: no bridge to SDL's Java classes
    list(APPEND SOURCE_FILES ${ANDROID_CORE_SOURCES})
  endif()
  # KairoST: only 32-bit ARM's NEON check uses cpufeatures (SDL_cpuinfo.c).
  if(SDL_CPU_ARM32)
    list(APPEND SOURCE_FILES ${ANDROID_NDK}/sources/android/cpufeatures/cpu-features.c)
    set_property(SOURCE "${ANDROID_NDK}/sources/android/cpufeatures/cpu-features.c" APPEND_STRING PROPERTY COMPILE_FLAGS " -Wno-declaration-after-statement")
  endif()
'''),
    ('sdl2/CMakeLists.txt',
     '''if(ANDROID)
  target_include_directories(sdl-build-options INTERFACE "${ANDROID_NDK}/sources/android/cpufeatures")
endif()''',
     '''if(ANDROID AND SDL_CPU_ARM32) # KairoST: see the cpufeatures sources above
  target_include_directories(sdl-build-options INTERFACE "${ANDROID_NDK}/sources/android/cpufeatures")
endif()'''),
]

# Hatari draws into the window surface of SDL's dummy video driver (core/kairo/main.c). SDL's
# Android video driver needs SDL's Java side; without it (SDL_KAIRO_NO_JAVA) an Android build has
# the dummy driver only, as other platforms without a display do.
SDL_ANDROID_VIDEO = [
    ('sdl2/CMakeLists.txt',
     '''  if(SDL_VIDEO)
    set(SDL_VIDEO_DRIVER_ANDROID 1)
''',
     '''  if(SDL_VIDEO AND NOT SDL_KAIRO_NO_JAVA) # KairoST: the dummy video driver only
    set(SDL_VIDEO_DRIVER_ANDROID 1)
'''),
]

# SDL's Android port is a bridge to its own Java classes (org.libsdl.app.SDLActivity), with its own
# JNI_OnLoad. In KairoST the Kairo frontend owns the Java side and the library's JNI_OnLoad. With
# SDL_KAIRO_NO_JAVA (core/deps.cmake) SDL is built without that bridge (src/core/android), and the
# few calls into it from the rest of SDL take their non-Android paths: files open with stdio,
# threads and getenv do not attach to Java, and there is no game controller mapping file in app
# storage, minimize-on-focus-loss setting or tablet check.
SDL_NO_JAVA = [
    ('sdl2/src/stdlib/SDL_getenv.c',
     '#if defined(__ANDROID__)\n    /* Make sure variables from the application manifest are available */\n',
     '#if defined(__ANDROID__) && !defined(SDL_KAIRO_NO_JAVA) /* KairoST: no SDL Java side */\n'
     '    /* Make sure variables from the application manifest are available */\n'),
    ('sdl2/src/file/SDL_rwops.c',
     '    }\n#if defined(__ANDROID__)\n#ifdef HAVE_STDIO_H\n    /* Try to open the file on the filesystem first */\n',
     '    }\n#if defined(__ANDROID__) && !defined(SDL_KAIRO_NO_JAVA) /* KairoST: stdio only */\n'
     '#ifdef HAVE_STDIO_H\n    /* Try to open the file on the filesystem first */\n'),
    ('sdl2/src/thread/pthread/SDL_systhread.c',
     'static void *RunThread(void *data)\n{\n#ifdef __ANDROID__\n',
     'static void *RunThread(void *data)\n{\n#if defined(__ANDROID__) && !defined(SDL_KAIRO_NO_JAVA) /* KairoST */\n'),
    ('sdl2/src/video/SDL_video.c',
     '#ifdef __ANDROID__\n    {\n        extern SDL_bool Android_JNI_ShouldMinimizeOnFocusLoss(void);\n',
     '#if defined(__ANDROID__) && !defined(SDL_KAIRO_NO_JAVA) /* KairoST */\n'
     '    {\n        extern SDL_bool Android_JNI_ShouldMinimizeOnFocusLoss(void);\n'),
    ('sdl2/src/SDL.c',
     '#if defined(__ANDROID__)\n    extern SDL_bool SDL_IsAndroidTablet(void);\n',
     '#if defined(__ANDROID__) && !defined(SDL_KAIRO_NO_JAVA) /* KairoST */\n    extern SDL_bool SDL_IsAndroidTablet(void);\n'),
    ('sdl2/src/joystick/SDL_gamecontroller.c',
     '#if defined(__ANDROID__)\n#include "SDL_system.h"\n#endif\n',
     '#if defined(__ANDROID__)\n#include "SDL_system.h"\n#endif\n'
     '#ifdef SDL_KAIRO_NO_JAVA /* KairoST: the API level from the NDK instead of SDL\'s Java side */\n'
     '#include <android/api-level.h>\n'
     '#define SDL_GetAndroidSDKVersion() android_get_device_api_level()\n'
     '#endif\n'),
    ('sdl2/src/joystick/SDL_gamecontroller.c',
     '#if defined(__ANDROID__)\n    return SDL_snprintf(path, size, "%s/controller_map.txt", SDL_AndroidGetInternalStoragePath()) < size;\n',
     '#if defined(__ANDROID__) && !defined(SDL_KAIRO_NO_JAVA) /* KairoST */\n'
     '    return SDL_snprintf(path, size, "%s/controller_map.txt", SDL_AndroidGetInternalStoragePath()) < size;\n'),
]

# Auto touch mode (Kairo#78): a program taking keys through TOS's console (BIOS Bconin(2)) is a
# keyboard program; one calling the AES (trap #2, D0 = $C8) is a GEM program, driven by the mouse.
# Bconstat(2) is not counted: GEM's desktop asks it many times a second (KairoSt_GuestInput).
HATARI_GUEST_INPUT = [
    ('hatari/src/bios.c',
     'bool Bios(void)\n{\n',
     '/* KairoST: Bconin(2) calls (KairoSt_GuestInput). */\n'
     'unsigned long kairost_console_reads;\n'
     '/* KairoST: cpu/newcpu.c\'s: a key taken from the console ends a wait for the mouse (KairoST#91). */\n'
     'extern bool kairost_aes_mouse_wait;\n\n'
     'bool Bios(void)\n{\n'),
    ('hatari/src/bios.c',
     '\t/* Get call */\n\tParams = Regs[REG_A7];\n\tBiosCall = STMemory_ReadWord(Params);\n\tParams += SIZE_WORD;\n',
     '\t/* Get call */\n\tParams = Regs[REG_A7];\n\tBiosCall = STMemory_ReadWord(Params);\n\tParams += SIZE_WORD;\n\n'
     '\t/* KairoST: a key taken from the console, for Auto touch mode */\n'
     '\tif (BiosCall == 0x2 && STMemory_ReadWord(Params) == 2)\n'
     '\t{\n\t\tkairost_console_reads++;\n\t\tkairost_aes_mouse_wait = false;\n\t}\n'),
    ('hatari/src/cpu/newcpu.c',
     '\t/* Handle Hatari GEM and BIOS traps */\n\tif (nr == 0x22) {\n',
     '\t/* KairoST: a program starts (GEMDOS Pexec), and waits for nothing yet (KairoST#91). */\n'
     '\tif (nr == 0x21 && STMemory_ReadWord(m68k_areg(regs, 7)) == 0x4B)\n'
     '\t\tkairost_aes_mouse_wait = false;\n'
     '\t/* Handle Hatari GEM and BIOS traps */\n\tif (nr == 0x22) {\n'
     '\t\t/* KairoST: an AES call, for Auto touch mode (KairoSt_GuestInput). TOS reads only D0\'s\n'
     '\t\t * low word (GEMcell leaves other bits in the high word, KairoST#90). */\n'
     '\t\tif ((m68k_dreg(regs, 0) & 0xFFFF) == 0xC8) {\n'
     '\t\t\tkairost_aes_calls++;\n'
     '\t\t\tkairost_aes_mouse_wait = kairost_aes_waits_for_mouse(m68k_dreg(regs, 1));\n'
     '\t\t}\n'),
    ('hatari/src/cpu/newcpu.c',
     '// address = format $2 stack frame address field\nstatic void ExceptionX (int nr, uaecptr address, uaecptr oldpc)\n',
     '/* KairoST: AES calls (KairoSt_GuestInput). */\nunsigned long kairost_aes_calls;\n'
     '/* KairoST: whether the last AES call waits for the mouse (KairoST#91): a GEM program waiting for\n'
     ' * input makes one call and stays in it, so its calls alone stop. Cleared when a program starts\n'
     ' * (Pexec) and when the guest takes a key from the console (bios.c). */\n'
     'bool kairost_aes_mouse_wait;\n\n'
     '/* KairoST: evnt_button (21), evnt_mouse (22), or evnt_multi (25) with MU_BUTTON, MU_M1 or MU_M2,\n'
     ' * from the AES parameter block at D1: its control array\'s opcode and its int_in\'s flags. */\n'
     'static bool kairost_aes_waits_for_mouse(uint32_t pb)\n{\n'
     '\tconst uint32_t control = STMemory_ReadLong(pb);\n'
     '\tconst uint16_t op = STMemory_ReadWord(control);\n'
     '\tif (op == 21 || op == 22)\n\t\treturn true;\n'
     '\treturn op == 25 && (STMemory_ReadWord(STMemory_ReadLong(pb + 8)) & (0x2 | 0x4 | 0x8)) != 0;\n}\n\n'
     '// address = format $2 stack frame address field\nstatic void ExceptionX (int nr, uaecptr address, uaecptr oldpc)\n'),
]

# Direct touch (Kairo#79) maps a point of the picture to the ST screen, inside its borders; the top
# border's height is screen.c's own (KairoSt_GuestPoint).
HATARI_BORDER_TOP = [
    ('hatari/src/screen.c',
     'static void Screen_SetSTResolution(bool bForceChange)\n{\n',
     '/* KairoST: the top border\'s height in ST lines (KairoSt_GuestPoint) */\n'
     'int Screen_KairoBorderTop(void)\n{\n\treturn nBorderPixelsTop;\n}\n\n'
     'static void Screen_SetSTResolution(bool bForceChange)\n{\n'),
    ('hatari/src/includes/screen.h',
     'extern void Screen_ModeChanged(bool bForceChange);\n',
     'extern void Screen_ModeChanged(bool bForceChange);\nextern int Screen_KairoBorderTop(void); /* KairoST */\n'),
]

# The guest's MIDI out (KairoST#93): every byte the guest writes to the MIDI ACIA's data register goes
# to the app (Kairo_MidiOutByte, core/kairo/main.c), whatever Hatari's own MIDI output does. The ACIA
# runs as before either way: the guest sees the same machine whether its MIDI goes to a port or nowhere.
HATARI_MIDI_OUT = [
    ('hatari/src/midi.c',
     '#include "video.h"\n',
     '#include "video.h"\n\nextern void Kairo_MidiOutByte(uint8_t byte); /* KairoST */\n'),
    ('hatari/src/midi.c',
     '\tMIDI_UpdateIRQ ();\n\n\tif (!ConfigureParams.Midi.bEnableMidi)\n\t\treturn;\n',
     '\tMIDI_UpdateIRQ ();\n\n\tKairo_MidiOutByte(nTxDataByte); /* KairoST */\n\n'
     '\tif (!ConfigureParams.Midi.bEnableMidi)\n\t\treturn;\n'),
]

# Hatari's temporary files (File_OpenTempFile: the virtual desktop INF file that starts a game's program,
# KairoST#96) come from tmpfile(), which Bionic makes in /data/local/tmp, where an app cannot write: on
# Android they are made in the machine's home instead (Kairo_OpenTempFile, core/kairo/main.c).
HATARI_TEMP_FILE = [
    ('hatari/src/file.c',
     '#include "file.h"\n',
     '#include "file.h"\n\n#if defined(__ANDROID__)\nextern FILE *Kairo_OpenTempFile(void); /* KairoST */\n#endif\n'),
    ('hatari/src/file.c',
     '\tfh = tmpfile();            /* Open temporary file */\n',
     '#if defined(__ANDROID__)\n\tfh = Kairo_OpenTempFile(); /* KairoST: tmpfile() writes /data/local/tmp */\n#else\n'
     '\tfh = tmpfile();            /* Open temporary file */\n#endif\n'),
]

# Hatari's random numbers (Hatari_rand: the FDC's index pulse and unreadable bytes, the IKBD's reply
# delays, MFP jitter) came from the C library's rand(), whose state no snapshot holds: a restored
# machine drew the numbers that followed the last draw before the restore, not those that followed
# the save, so a state saved during a disk load replayed apart from the saved run (Gemcell saved at
# frame 600 dealt another hand). Hatari draws from its own generator (xorshift64), whose state is in
# the snapshot. KairoST#98.
HATARI_SNAPSHOT_RANDOM = [
    ('hatari/src/utils.c',
     'void\tHatari_srand ( unsigned int seed )\n{\n\tsrand(seed);\n}\n',
     '/* KairoST: Hatari\'s own generator, whose state a memory snapshot holds, so a restored machine\n'
     ' * draws the numbers the saved one would have drawn (KairoST#98). */\n'
     'static uint64_t Hatari_RandState = 0x9e3779b97f4a7c15ULL;\n\n'
     'void\tHatari_srand ( unsigned int seed )\n{\n'
     '\t/* The constant is odd and the shifted seed even, so the state is never 0, where xorshift stays */\n'
     '\tHatari_RandState = ( (uint64_t)seed << 1 ) ^ 0x9e3779b97f4a7c15ULL;\n}\n'),
    ('hatari/src/utils.c',
     'int\tHatari_rand ( void )\n{\n\treturn rand();\n}\n',
     'int\tHatari_rand ( void )\n{\n'
     '\tHatari_RandState ^= Hatari_RandState << 13;\n'
     '\tHatari_RandState ^= Hatari_RandState >> 7;\n'
     '\tHatari_RandState ^= Hatari_RandState << 17;\n'
     '\treturn (int)( Hatari_RandState >> 33 );\t/* 0 to 2^31-1, as rand() may give */\n}\n\n'
     '/* KairoST: the generator\'s state, in a memory snapshot. */\n'
     'void\tHatari_Rand_MemorySnapShot_Capture ( bool bSave )\n{\n'
     '\tMemorySnapShot_Store(&Hatari_RandState, sizeof(Hatari_RandState));\n}\n'),
    ('hatari/src/utils.c',
     '#include "utils.h"\n',
     '#include "utils.h"\n#include "memorySnapShot.h" /* KairoST */\n'),
    ('hatari/src/includes/utils.h',
     '#include <stdlib.h>\n',
     '#include <stdlib.h>\n#include <stdbool.h> /* KairoST: Hatari_Rand_MemorySnapShot_Capture */\n'),
    ('hatari/src/includes/utils.h',
     'extern int\tHatari_rand\t\t( void );\n',
     'extern int\tHatari_rand\t\t( void );\n'
     'extern void\tHatari_Rand_MemorySnapShot_Capture ( bool bSave ); /* KairoST */\n'),
    ('hatari/src/memorySnapShot.c',
     '\t\tSCU_MemorySnapShot_Capture(true);\n',
     '\t\tSCU_MemorySnapShot_Capture(true);\n'
     '\t\tHatari_Rand_MemorySnapShot_Capture(true);\t/* KairoST */\n'),
    ('hatari/src/memorySnapShot.c',
     '\t\tSCU_MemorySnapShot_Capture(false);\n',
     '\t\tSCU_MemorySnapShot_Capture(false);\n'
     '\t\tif (bKairoStLayout)\t/* KairoST: a 2.6.1 snapshot does not hold it */\n'
     '\t\t\tHatari_Rand_MemorySnapShot_Capture(false);\n'),
    # Snapshots saved by every KairoST release before this change are Hatari 2.6.1's and must still
    # load: KairoST's own snapshots carry their own version string, and a 2.6.1 snapshot restores
    # as before, without the generator's state (it has none to give).
    ('hatari/src/memorySnapShot.c',
     '#define VERSION_STRING      "2.6.1"   /* Version number of compatible memory snapshots - Always 6 bytes (inc\' NULL) */\n',
     '#define VERSION_STRING      "2.6.1"   /* Version number of compatible memory snapshots - Always 6 bytes (inc\' NULL) */\n'
     '/* KairoST: its snapshots are Hatari 2.6.1\'s with the random generator\'s state after the rest\n'
     ' * (Hatari_Rand_MemorySnapShot_Capture, KairoST#98), marked by their own version string. A 2.6.1\n'
     ' * snapshot, as every KairoST release before saved, restores as before, without it. */\n'
     '#define KAIROST_VERSION_STRING "KST.1"\n'
     '_Static_assert(sizeof(KAIROST_VERSION_STRING) == sizeof(VERSION_STRING), "the version string is always 6 bytes");\n'
     'static bool bKairoStLayout;\t/* KairoST: whether the open snapshot holds the generator\'s state */\n'),
    ('hatari/src/memorySnapShot.c',
     '\t\tbCaptureSave = true;\n\t\t/* Store version string */\n\t\tMemorySnapShot_Store(VersionString, sizeof(VersionString));\n',
     '\t\tbCaptureSave = true;\n\t\t/* Store version string */\n'
     '\t\tbKairoStLayout = true;\t/* KairoST */\n'
     '\t\tmemcpy(VersionString, KAIROST_VERSION_STRING, sizeof(VersionString));\n'
     '\t\tMemorySnapShot_Store(VersionString, sizeof(VersionString));\n'),
    ('hatari/src/memorySnapShot.c',
     '\t\t/* Does match current version? */\n\t\tif (strcmp(VersionString, VERSION_STRING))\n',
     '\t\t/* Does match current version? */\n'
     '\t\t/* KairoST: its own layout, or Hatari 2.6.1\'s (KairoST releases before KairoST#98) */\n'
     '\t\tbKairoStLayout = !strcmp(VersionString, KAIROST_VERSION_STRING);\n'
     '\t\tif (!bKairoStLayout && strcmp(VersionString, VERSION_STRING))\n'),
    ('hatari/src/memorySnapShot.c',
     '#include "hatari-glue.h"\n',
     '#include "hatari-glue.h"\n#include "utils.h" /* KairoST */\n'),
]

# A snapshot restore puts the FDC back (FDC_MemorySnapShot_Capture), then the floppies: it ejects
# both drives and inserts each saved disk again (Floppy_MemorySnapShot_Capture), and the eject and
# insert reset the FDC's restored drive state: the index pulse's time (a new random rotation while
# the motor runs, or none), whether a disk is in, and the disk-change signal. A state saved while
# the motor ran then read its sectors at other times than the saved run (Gemcell saved at frame
# 600, during its load). The floppy restore keeps the drives' restored state and puts it back after
# inserting the disks. KairoST#98.
HATARI_SNAPSHOT_FDC_DRIVES = [
    ('hatari/src/includes/fdc.h',
     'extern void\tFDC_EjectFloppy ( int Drive );\n',
     'extern void\tFDC_EjectFloppy ( int Drive );\n'
     'extern void\tFDC_MemorySnapShot_KeepDrives ( void ); /* KairoST */\n'
     'extern void\tFDC_MemorySnapShot_PutBackDrives ( void ); /* KairoST */\n'),
    ('hatari/src/fdc.c',
     'void\tFDC_EjectFloppy ( int Drive )\n{\n',
     '/* KairoST: the drives\' state as a snapshot restored it, kept across the floppy restore\'s eject\n'
     ' * and insert of its disks, which reset it (Floppy_MemorySnapShot_Capture, KairoST#98). */\n'
     'static FDC_DRIVE_STRUCT FDC_DRIVES_Restored[ MAX_FLOPPYDRIVES ];\n\n'
     'void\tFDC_MemorySnapShot_KeepDrives ( void )\n{\n'
     '\tmemcpy ( FDC_DRIVES_Restored , FDC_DRIVES , sizeof ( FDC_DRIVES ) );\n}\n\n'
     'void\tFDC_MemorySnapShot_PutBackDrives ( void )\n{\n'
     '\tmemcpy ( FDC_DRIVES , FDC_DRIVES_Restored , sizeof ( FDC_DRIVES ) );\n}\n\n'
     'void\tFDC_EjectFloppy ( int Drive )\n{\n'),
    ('hatari/src/floppy.c',
     '\t/* If restoring then eject old drives first! */\n\tif (!bSave)\n\t\tFloppy_EjectBothDrives();\n',
     '\t/* If restoring then eject old drives first! */\n\tif (!bSave)\n\t{\n'
     '\t\tFDC_MemorySnapShot_KeepDrives();\t/* KairoST: the eject and insert reset them */\n'
     '\t\tFloppy_EjectBothDrives();\n\t}\n'),
    ('hatari/src/floppy.c',
     '\t\tif ( !bSave && ( EmulationDrives[i].bDiskInserted ) )\n\t\t\tFDC_InsertFloppy ( i );\n\t}\n}\n',
     '\t\tif ( !bSave && ( EmulationDrives[i].bDiskInserted ) )\n\t\t\tFDC_InsertFloppy ( i );\n\t}\n'
     '\tif (!bSave)\n\t\tFDC_MemorySnapShot_PutBackDrives();\t/* KairoST */\n}\n'),
]

PATCHES = {
    'hatari-emutos-welcome': HATARI_EMUTOS_WELCOME,
    'hatari-fdc-motor': HATARI_FDC_MOTOR,
    'hatari-midi-out': HATARI_MIDI_OUT,
    'hatari-single-lines': HATARI_SINGLE_LINES,
    'hatari-snapshot-failed': HATARI_SNAPSHOT_FAILED,
    'hatari-state-paths': HATARI_STATE_PATHS,
    'hatari-stop-skip': HATARI_STOP_SKIP,
    'hatari-stx-empty-track': HATARI_STX_EMPTY_TRACK,
    'hatari-temp-file': HATARI_TEMP_FILE,
    'sdl-android-sources': SDL_ANDROID_SOURCES,
    'sdl-android-video': SDL_ANDROID_VIDEO,
    'sdl-dummy-rgba': SDL_DUMMY_RGBA,
    'sdl-no-java': SDL_NO_JAVA,
    'hatari-guest-input': HATARI_GUEST_INPUT,
    'hatari-border-top': HATARI_BORDER_TOP,
    'hatari-snapshot-random': HATARI_SNAPSHOT_RANDOM,
    'hatari-snapshot-fdc-drives': HATARI_SNAPSHOT_FDC_DRIVES,
}
