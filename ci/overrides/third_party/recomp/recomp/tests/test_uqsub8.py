"""Run translated ARM/Thumb UQSUB8 against an exhaustive byte-lane oracle.
Usage: python recomp/tests/test_uqsub8.py [C++ compiler]
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB
from armrecomp.frontend import Instruction
from armrecomp.semantics import translate


def main():
    functions = []
    calls = []
    for thumb in (False, True):
        md = Cs(CS_ARCH_ARM, CS_MODE_THUMB if thumb else CS_MODE_ARM)
        md.detail = True
        for d, n, m in ((0, 1, 2), (1, 1, 2), (2, 1, 2), (0, 1, 1)):
            if thumb:
                code = (0xfac0 | n).to_bytes(2, 'little') + (0xf050 | d << 8 | m).to_bytes(2, 'little')
            else:
                code = (0xe6600ff0 | n << 16 | d << 12 | m).to_bytes(4, 'little')
            cs = next(md.disasm(code, 0x1000))
            assert cs.mnemonic == 'uqsub8', cs.mnemonic
            t = translate(Instruction(cs.address, cs.size, None, cs), thumb, {}, 0x1000, 0x1004, {})
            assert t.kind == 'seq', t.stmts
            assert not t.flags_read and not t.flags_written
            name = f'case_{int(thumb)}_{d}_{n}_{m}'
            functions.append('void ' + name + '(GuestContext *ctx) {\n' + '\n'.join(t.stmts) + '\n}')
            calls.append(f'check({name}, {d}, {n}, {m});')
    source = '''#include "armrecomp.h"
#include <cassert>
#include <cstdio>
using namespace armrecomp;
'''+ '\n'.join(functions) + '''
void check(void (*fn)(GuestContext*), int d, int n, int m) {
    for (unsigned a = 0; a < 256; ++a) for (unsigned b = 0; b < 256; ++b) {
        GuestContext ctx{};
        ctx.n = ctx.z = ctx.c = ctx.v = ctx.q = 1;
        ctx.ge = 0xa;
        ctx.r[n] = a | (255-a)<<8 | b<<16 | (255-b)<<24;
        ctx.r[m] = b | a<<8 | (255-b)<<16 | (255-a)<<24;
        GuestContext expected = ctx;
        unsigned result = 0;
        for (unsigned shift = 0; shift < 32; shift += 8) {
            int delta = int((ctx.r[n] >> shift) & 255) - int((ctx.r[m] >> shift) & 255);
            result |= unsigned(delta < 0 ? 0 : delta) << shift;
        }
        expected.r[d] = result;
        fn(&ctx);
        assert(std::memcmp(&ctx, &expected, sizeof(ctx)) == 0);
    }
}
int main() {
''' + '\n'.join(calls) + '\nstd::puts("UQSUB8: 8 encodings, 524288 lane/alias cases passed");\n}\n'
    compiler = sys.argv[1] if len(sys.argv) > 1 else shutil.which('c++')
    if not compiler:
        raise SystemExit('Pass a C++20 compiler path')
    with tempfile.TemporaryDirectory(prefix='uqsub8-') as tmp:
        cpp = Path(tmp) / 'check.cpp'
        exe = Path(tmp) / ('check.exe' if os.name == 'nt' else 'check')
        cpp.write_text(source, encoding='utf-8')
        subprocess.run([compiler, '-std=c++20', '-O2', '-I' + str(Path(__file__).resolve().parents[1] / 'runtime'), str(cpp), '-o', str(exe)], check=True)
        env = dict(os.environ)
        env['PATH'] = str(Path(compiler).resolve().parent) + os.pathsep + env.get('PATH', '')
        subprocess.run([str(exe)], env=env, check=True)


if __name__ == '__main__':
    main()
