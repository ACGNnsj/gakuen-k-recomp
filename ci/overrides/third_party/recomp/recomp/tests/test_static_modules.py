"""Link two same-address modules without DLLs. Usage: python test_static_modules.py [cmake]."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recompile import HEADER


def main():
    source = Path(__file__).resolve().parents[1]
    cmake = sys.argv[1] if len(sys.argv) > 1 else shutil.which('cmake')
    assert cmake, 'Pass a CMake executable'
    with tempfile.TemporaryDirectory(prefix='aot-static-') as tmp:
        root = Path(tmp)
        for name in ('alpha', 'beta'):
            module = root / 'generated' / name
            module.mkdir(parents=True)
            (module / 'funcs.h').write_text('', encoding='utf-8')
            (module / 'table.cpp').write_text(HEADER.format(elf=name) + '''
void f_1000(GuestContext *ctx) { ctx->r[0] = rd8(0); call_import(ctx, 42); }
extern const AotFunction g_functions[] = {{0x1001, 2, f_1000}};
extern const uint32_t g_function_count = 1;
extern const uint64_t g_code_hash = 0;
extern const char g_module_name[] = "''' + name + '''.elf";
extern const uint32_t g_patched[] = {0};
extern const uint32_t g_patched_count = 0;
extern const AotResume g_resumes[] = {{0x1003, 0x1001, f_1000}};
extern const uint32_t g_resume_count = 1;
}
''', encoding='utf-8')
        (root / 'CMakeLists.txt').write_text('''cmake_minimum_required(VERSION 3.20)
project(static_check CXX)
set(CMAKE_CXX_STANDARD 20)
set(GENERATED_DIR "${CMAKE_CURRENT_SOURCE_DIR}/generated" CACHE PATH "")
set(RECOMP_MODULES "alpha;beta" CACHE STRING "")
set(RECOMP_STATIC ON CACHE BOOL "")
set(RECOMP_TESTS OFF CACHE BOOL "")
add_subdirectory("''' + source.as_posix() + '''" recomp)
add_executable(check check.cpp)
target_include_directories(check PRIVATE "''' + (source / 'runtime').as_posix() + '''")
target_link_libraries(check PRIVATE recomp_static)
''', encoding='utf-8')
        (root / 'check.cpp').write_text('''#include "aot_abi.h"
#include "aot_static_modules.h"
#undef NDEBUG
#include <cassert>
#include <cstring>
#include <cstdio>
using namespace armrecomp;
void alpha(GuestContext *c, uint32_t a) { assert(a == 42); c->r[1] = 11; }
void beta(GuestContext *c, uint32_t a) { assert(a == 42); c->r[1] = 22; }
int main() {
    static_assert(sizeof(aot_static_modules) / sizeof(aot_static_modules[0]) == 2);
    uint8_t a[] = {7}, b[] = {9};
    AotHost ha{AOT_ABI_VERSION, sizeof(GuestContext), a, nullptr, alpha, nullptr, nullptr};
    AotHost hb{AOT_ABI_VERSION, sizeof(GuestContext), b, nullptr, beta, nullptr, nullptr};
    assert(!aot_static_modules[0](nullptr));
    auto bad = ha; ++bad.abi_version; assert(!aot_static_modules[0](&bad));
    bad = ha; ++bad.context_size; assert(!aot_static_modules[0](&bad));
    const auto ma = aot_static_modules[0](&ha), mb = aot_static_modules[1](&hb);
    assert(ma && mb && ma != mb);
    assert(std::strcmp(ma->name, "alpha.elf") == 0 && std::strcmp(mb->name, "beta.elf") == 0);
    GuestContext ca{}, cb{};
    ma->functions[0].fn(&ca); mb->functions[0].fn(&cb);
    assert(ca.r[0] == 7 && ca.r[1] == 11 && cb.r[0] == 9 && cb.r[1] == 22);
    ca = {}; ma->resumes[0].fn(&ca); assert(ca.r[0] == 7 && ca.r[1] == 11);
    std::puts("Static AOT: same-address symbols, isolated memory/hooks, ABI rejection and resume passed");
}
''', encoding='utf-8')
        subprocess.run([cmake, '-S', str(root), '-B', str(root / 'build')], check=True)
        subprocess.run([cmake, '--build', str(root / 'build'), '--config', 'Release'], check=True)
        matches = list((root / 'build').rglob('check.exe' if os.name == 'nt' else 'check'))
        assert len(matches) == 1, matches
        subprocess.run([str(matches[0])], check=True)
        if os.name == 'nt':
            subprocess.run([cmake, '-S', str(source), '-B', str(root / 'dll'), '-DGENERATED_DIR=' + str(root / 'generated'), '-DRECOMP_MODULES=alpha;beta', '-DRECOMP_STATIC=OFF', '-DRECOMP_TESTS=OFF'], check=True)
            subprocess.run([cmake, '--build', str(root / 'dll'), '--config', 'Release'], check=True)
            assert len(list((root / 'dll').rglob('ssd_aot_*.dll'))) == 2
            print('Default DLL mode: both modules built')


if __name__ == '__main__':
    main()
