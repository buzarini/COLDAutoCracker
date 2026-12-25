# COLDAutoCracker

A one-click Windows tool that automates the setup of Steam emulators and coldloader files for your games — select an EXE, and it handles the rest.

## Features

- 🖱️ Drag & drop the game executable (or browse for it)
- 🔍 Automatic architecture detection (x86 / x64)
- 🎮 Steam Store lookup: resolves game name → AppID automatically
- ⬇️ One-click download of all required emulator files (coldloader, coldloader-proxy, gbe_fork, gse_fork_tools)
- ⚙️ Config generation via `generate_emu_config`
- 🔀 Switchable loader proxy: `version.dll` or `winmm.dll`
- 📋 Color-coded, tree-style logging of every step
- 🧹 Automatic cleanup of temporary files

## How to Use

1. Download the latest release from the [Releases](https://github.com/buzarini/COLDAutoCracker/releases/latest) page and extract the ZIP.
2. Run `COLDAutoCracker.exe`.
3. Drag the game EXE into the window (or press **Browse**).
4. Press **Download** (first run only) to fetch the emulator files.
5. Choose your loader proxy: **version.dll** or **winmm.dll**.
6. Press **Generate** — done. Launch your game.

## Credits

- [coldloader](https://github.com/denuvosanctuary/coldloader) — thanks for the lightweight, reliable Steam loader at the heart of this tool.
- [coldloader-proxy](https://github.com/denuvosanctuary/coldloader-proxy) — thanks for the proxy DLL that makes seamless injection possible.
- [gbe_fork](https://github.com/Detanup01/gbe_fork) — thanks for the actively maintained GBE fork providing steamclient emulation and overlay support.
- [gse_fork_tools](https://github.com/alex47exe/gse_fork_tools) — thanks for the config generator fork used to produce `steam_settings` for each AppID.
- [RUNEAutoCracker](https://github.com/Mush-iii/RUNEAutoCracker) — thanks for the inspiration and the UI/UX ideas this project was modeled after.

## License

This project is licensed under the [BSD-3-Clause License](LICENSE).
