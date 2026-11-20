// Vita3K emulator project
// Copyright (C) 2026 Vita3K team
//
// This program is free software; you can redistribute it and/or modify
// it under the terms of the GNU General Public License as published by
// the Free Software Foundation; either version 2 of the License, or
// (at your option) any later version.
//
// This program is distributed in the hope that it will be useful,
// but WITHOUT ANY WARRANTY; without even the implied warranty of
// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
// GNU General Public License for more details.
//
// You should have received a copy of the GNU General Public License along
// with this program; if not, write to the Free Software Foundation, Inc.,
// 51 Franklin Street, Fifth Floor, Boston, MA 02110-1301 USA.

// gakuen-k.exe: Gakuen K -Wonderful School Days- V Edition (PCSG00654) on the shared single-game
// frontend (game-frontend/profile.h). The gakuen-k project's docs describe the port.
//
// Phase 1 of that project: the game's profile and settings file only. Its saves, controls (touch
// actions from its own UI) and resolution come in later phases.

#include "../../game-frontend/profile.h"

#include <config/state.h>
#include <emuenv/state.h>
#include <module/load_module.h>
#include <modules/module_parent.h>
#include <util/log.h>

// provides WinMain for the windowed executable, which calls main below
#include <SDL3/SDL_main.h>

namespace {

namespace layout = game_frontend::layout;

constexpr const char *TITLE_ID = "PCSG00654";

game_frontend::IniLayout ini_layout() {
    const std::string id = "gakuen-k", exe = "gakuen-k.exe";
    return {
        "gakuen-k settings. Lines starting with ; are comments; delete the ; to use a line.",
        {
            layout::paths(TITLE_ID, id, exe),
            { "display", "",
                { layout::scale(), layout::window_scale(), layout::fullscreen(id, exe), layout::vsync(),
                    layout::filter(), layout::mipmaps(false) } },
            layout::audio(),
#ifdef VITA3K_STATIC_AOT
            layout::recompiled(id),
#else
            layout::recompiled(id, /*jit_by_default=*/true),
#endif
            layout::debug(id),
            layout::keyboard(),
            layout::gamepad(),
            layout::touch("; None yet: the game's touch actions are to come from its own UI.\n"),
        },
    };
}

} // namespace

int main(int argc, char *argv[]) {
    game_frontend::Profile profile;
    profile.title_id = TITLE_ID;
    profile.name = "Gakuen K -Wonderful School Days- V Edition";
    profile.id = "gakuen-k";
    profile.ini = ini_layout();
    profile.hooks.before_dump_quit = [](game_frontend::Context &ctx) {
        // The unattended installer may still be on a notice when it collects firmware ELFs.
        for (const auto module : { SCE_SYSMODULE_SYSTEM_GESTURE, SCE_SYSMODULE_AVPLAYER }) {
            if (!is_module_loaded(ctx.emuenv->kernel, module) && !load_sys_module(*ctx.emuenv, module))
                LOG_ERROR("--dump-elfs: could not load firmware module {}", static_cast<int>(module));
        }
    };
    return game_frontend::run(profile, argc, argv);
}
