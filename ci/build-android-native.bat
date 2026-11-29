@echo off
setlocal
set "ROOT=%~dp0.."
if not defined ANDROID_SDK_ROOT (
  echo ANDROID_SDK_ROOT is required.
  exit /b 2
)
if not defined ANDROID_NDK_ROOT (
  echo ANDROID_NDK_ROOT is required.
  exit /b 2
)
if not defined CMAKE_EXE set "CMAKE_EXE=%ANDROID_SDK_ROOT%\cmake\3.22.1\bin\cmake.exe"
if not defined NINJA_EXE set "NINJA_EXE=%ANDROID_SDK_ROOT%\cmake\3.22.1\bin\ninja.exe"
if not defined AOT_GENERATED set "AOT_GENERATED=%ROOT%\build\static-native-check\generated"
set "BUILD_DIR=%ROOT%\build-android-native"
set "SOURCE_DIR=%ROOT%\third_party\vita3k"
rem perl (Git) and make (MSYS2) for the in-tree OpenSSL@4 Android build
if exist "C:\Program Files\Git\usr\bin" set "PATH=C:\Program Files\Git\usr\bin;%PATH%"
if exist "C:\msys64\usr\bin" set "PATH=C:\msys64\usr\bin;%PATH%"

if not exist "%AOT_GENERATED%" (
  echo AOT_GENERATED does not exist: %AOT_GENERATED%
  exit /b 2
)

"%CMAKE_EXE%" -S "%SOURCE_DIR%" -B "%BUILD_DIR%" -G Ninja -DCMAKE_MAKE_PROGRAM="%NINJA_EXE%" ^
  -DCMAKE_TOOLCHAIN_FILE="%ANDROID_NDK_ROOT%\build\cmake\android.toolchain.cmake" ^
  -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-28 ^
  -DCMAKE_BUILD_TYPE=Release -DANDROID_STL=c++_shared ^
  -DVITA3K_GAMES_ONLY=ON -DVITA3K_DYNARMIC=OFF -DUSE_LTO=NEVER ^
  -DUSE_DISCORD_RICH_PRESENCE=OFF -DRECOMP_JOBS=2 ^
  -DVITA3K_STATIC_AOT_SOURCE="%ROOT%\third_party\recomp\recomp" ^
  -DVITA3K_STATIC_AOT_GENERATED="%AOT_GENERATED%" ^
  -DRECOMP_MODULES="eboot;libc;libfios2;fw_sysmodule;fw_libSceFt2;fw_libpvf;fw_libsystemgesture;fw_libscemp4;fw_libsceavplayer" ^
  -DFFMPEG_GIT_SHA=e744193 -DSDL_SHARED=ON -DSDL_STATIC=OFF
if errorlevel 1 exit /b %errorlevel%

"%CMAKE_EXE%" --build "%BUILD_DIR%" --target gakuen-k --parallel 3
exit /b %errorlevel%
