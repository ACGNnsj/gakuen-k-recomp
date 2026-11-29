@echo off
call "C:\Program Files\Microsoft Visual Studio\18\Enterprise\VC\Auxiliary\Build\vcvars64.bat" >nul 2>&1
set "PATH=C:\Program Files\Microsoft Visual Studio\18\Enterprise\Common7\IDE\CommonExtensions\Microsoft\CMake\CMake\bin;C:\Program Files\Microsoft Visual Studio\18\Enterprise\Common7\IDE\CommonExtensions\Microsoft\CMake\Ninja;%PATH%"
set "VCToolsVersion=14.51.36231"
set "B2_EXECUTABLE=C:\msys64\clang64\bin\b2.exe"
cd /d D:\consoles\psv\gakuen-k-recomp
cmake -S third_party/recomp/recomp -B build/install-gakuen-k/build -G Ninja -DCMAKE_BUILD_TYPE=Release -DGENERATED_DIR=D:/consoles/psv/gakuen-k-recomp/build/install-gakuen-k/generated -DRECOMP_MODULES=eboot -DRECOMP_TESTS=OFF -DRECOMP_JOBS=4 -DRECOMP_BISECT=ON > build/bisect-build.log 2>&1
cmake --build build/install-gakuen-k/build >> build/bisect-build.log 2>&1
echo DONE:%ERRORLEVEL% >> build/bisect-build.log 2>&1
