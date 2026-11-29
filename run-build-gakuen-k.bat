@echo off
call "C:\Program Files\Microsoft Visual Studio\18\Enterprise\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
set "PATH=C:\Program Files\Microsoft Visual Studio\18\Enterprise\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin;C:\Program Files\Microsoft Visual Studio\18\Enterprise\Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja;%PATH%"
set "VCToolsVersion=14.51.36231"
set "B2_EXECUTABLE=C:\msys64\clang64\bin\b2.exe"
echo B2=%B2_EXECUTABLE%
cd /d D:\consoles\psv\gakuen-k-recomp
python -I third_party\recomp\tools\build-vita3k.py --project . --games-only --target gakuen-k
