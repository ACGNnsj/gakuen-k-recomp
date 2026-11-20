add_library(
    audio
    STATIC
    src/audio.cpp
    src/impl/sdl_audio.cpp)

target_include_directories(audio PUBLIC include)
target_link_libraries(audio PRIVATE util SDL3::SDL3)
if(IOS)
    target_compile_definitions(audio PRIVATE VITA3K_SDL_AUDIO_ONLY=1)
else()
    target_sources(audio PRIVATE src/impl/cubeb_audio.cpp)
    target_link_libraries(audio PRIVATE cubeb)
endif()
