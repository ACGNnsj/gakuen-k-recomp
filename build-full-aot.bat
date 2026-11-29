@echo off
call "C:\Program Files\Microsoft Visual Studio\18\Enterprise\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
set "PATH=C:\Program Files\Microsoft Visual Studio\18\Enterprise\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin;C:\Program Files\Microsoft Visual Studio\18\Enterprise\Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja;%PATH%"
set "VCToolsVersion=14.52.37025"
cd /d D:\consoles\psv\gakuen-k-recomp
cmake -S third_party/recomp/recomp -B build/install-gakuen-k/build -G Ninja -DCMAKE_BUILD_TYPE=Release -DGENERATED_DIR=D:/consoles/psv/gakuen-k-recomp/build/install-gakuen-k/generated -DRECOMP_MODULES=eboot;libc;libfios2;fw_sysmodule;fw_libSceFt2;fw_libpvf -DRECOMP_TESTS=OFF -DRECOMP_JOBS=4 -DRECOMP_BISECT=OFF > build/full-aot-build.log 2>&1
cmake --build build/install-gakuen-k/build >> build/full-aot-build.log 2>&1
echo DONE:%ERRORLEVEL% >> build/full-aot-build.log 2>&1
