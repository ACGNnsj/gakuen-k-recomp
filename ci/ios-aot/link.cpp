#include "aot_abi.h"
#include "aot_static_modules.h"
#include <iterator>

extern "C" unsigned gakuen_k_aot_module_count() {
    return std::size(aot_static_modules);
}
extern "C" const armrecomp::AotModule *gakuen_k_aot_module(unsigned index, const armrecomp::AotHost *host) {
    return index < std::size(aot_static_modules) ? aot_static_modules[index](host) : nullptr;
}
