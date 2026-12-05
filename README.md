# TaxClicker

An auto clicker, multi-point clicker and macro recorder for Windows, built with Python and PySide6.

![TaxClicker demo](docs/images/demo.gif)

**[⬇ Download the latest release](https://github.com/Taxperia/AutoClicker/releases/latest)**: grab `TaxClicker-windows-portable.zip`, extract it and run `TaxClicker.exe`. No installation needed.

> **Warning:** Games with anti-cheat protection, and many online services, do not allow this kind of automation under their terms of use. Only use this software where it is permitted. Run the app as administrator if it cannot send input to another program.

## Features

### Auto Clicker
- Fixed CPS or unlimited CPS
- Left, right or middle mouse button
- **Toggle** (press on, press off) or **Hold** (active while the key is held) mode
- Repeated clicks or holding the button down
- Global hotkey on any keyboard key or mouse button (including X1/X2 side buttons)
- Target window: only click while a chosen window is active
- **Random delay (±ms)** so the timing looks human

![Auto Clicker](docs/images/autoclicker.png)

### Multi-Point Clicker
Place numbered circles anywhere on the screen, drag them into position, and start. It works like the multi-target auto clickers on mobile.
- **Independent mode:** each circle clicks on its own interval
- **Sequential mode:** circles click in order (1 → 2 → 3 …), for a set number of cycles or forever
- Per-point interval (ms), mouse button and enabled/disabled state
- Circles are click-through while running, so they never block the clicks
- Random delay (±ms) and position jitter (±px)
- Add a point at the screen center, or at the cursor position after 3 seconds
- Right-click a circle to delete it; its own start/stop hotkey

![Multi-Point Clicker](docs/images/multipoint.png)

### Macro Recorder
- Records keyboard and mouse globally (move, click, scroll, key press/release) with timings
- "Do not record mouse" option for keyboard-only macros
- Delays are shown in **milliseconds** and can be edited by double-clicking; set the delay for selected or all events
- Delete events, remove all mouse moves (total timing is kept), playback speed (%)
- Repeat N times or **infinite loop**, with an optional random delay
- Overlay in the top-left corner with controls and a live log while recording
- Global hotkeys for start / pause / stop / play and **Panic / Stop All**
- Profiles: save, load, delete, import and export
- **Import/export Macro Recorder `.mcr` scripts** as well as TaxClicker JSON

![Macro Recorder](docs/images/recorder.png)

### Macros and Text Macros
- **Macros:** several independent auto clickers, each with its own button, CPS, mode and hotkey
- **Text Macros:** type a saved text when a key combination is pressed (for example `Alt+H` types "Hello, how are you?")

| Macros | Text Macros |
| --- | --- |
| ![Macros](docs/images/macros.png) | ![Text Macros](docs/images/text_macros.png) |

### Settings
- 4 themes: Light, Dark, Nord, Purple
- 8 languages: English, Türkçe, Español, Deutsch, Français, Русский, 中文, العربية
- Hide to the **system tray** when minimized or closed (tray menu: Show, Panic Stop, Quit)
- **Backup & restore:** settings, hotkeys, macros, text macros, multi-point layouts and recording profiles in a single `.zip`
- Built-in updater that checks GitHub Releases (on startup, from Settings, or with `Ctrl+U`)

![Settings](docs/images/settings.png)

Settings are stored in `%APPDATA%\MacroAutoClicker\settings.json`, and recording profiles in `%APPDATA%\MacroAutoClicker\profiles\`.

## Running from source

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## Building

```powershell
pip install pyinstaller pillow
pyinstaller --clean -y TaxClicker.spec
```

The portable build is written to `dist/TaxClicker/`.

## Releases and updates
- App and repository metadata live in [`core/app_meta.py`](./core/app_meta.py).
- The release workflow is in [`.github/workflows/release.yml`](./.github/workflows/release.yml). Pushing a tag such as `v1.1.0` builds the Windows portable package and attaches it to a GitHub release as `TaxClicker-windows-portable.zip`.
- The in-app updater downloads that portable package, replaces its own folder with the new version and restarts. Keep the asset name `TaxClicker-windows-portable.zip` so the updater can find it.

## Tips
- Unlimited CPS is very aggressive, so always assign a **Panic / Stop All** hotkey.
- While recording, the overlay area is ignored so clicks on it are not recorded.
- In full-screen games the overlay and the circles may not stay on top. Use borderless windowed mode instead.

## Known limitations
- May not work in games with anti-cheat protection, where it may also break the game's rules.
- Input simulated through Python and `pynput` can be filtered out by some applications.
- `.mcr` import supports keyboard, mouse and delay commands. Other Macro Recorder commands (such as `GOTO` or loops) are skipped and counted in the status bar.

## License

[MIT](./LICENSE)
