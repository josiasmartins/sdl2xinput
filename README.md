# SDL2XInput

Converts controllers read through SDL2 (DirectInput, generic, PS4, PS5, Switch Pro, ...) into
**virtual Xbox 360 (XInput) controllers** on Windows, using the ViGEmBus driver.
Modern dark UI, **multiple controllers at the same time** (each one gets its own virtual Xbox 360 pad).

## Features

- One card per controller, each with its own **Connect / Disconnect** button.
- Options for all controllers: dead zone, A/B and X/Y swap, Y-axis inversion (left and right).
- **Hide the original controller** with HidHide, so games only see the virtual pad.
- **Auto-reconnect** of controllers you have used before.
- Terminal mode (`--cli`) for the lowest latency.
- ViGEmBus and HidHide are installed by the app when missing.

## Install

Grab `SDL2XInput.exe` from [Releases](../../releases). No Python required.

- If **ViGEmBus** is not installed, the app offers to install it for you.
- The executables are unsigned, so Windows SmartScreen may warn on first run.

## Usage

Each detected controller has its own card with a **Connect / Disconnect** button. Controllers plugged in or
unplugged while the app is running are detected automatically.

### Hide the original controller

Uses [HidHide](https://github.com/nefarius/HidHide). If it is missing, the app offers to download the official
installer (signature verified) and install it. **Windows must be restarted** (or the controller replugged) before
the filter takes effect. The original reappears when you disconnect or close the app.

### Auto-reconnect

Controllers you have connected before are connected again when plugged back in (or when the app starts).
**Disconnect** keeps a controller off until it is unplugged and replugged. It can be turned off in the options.
Settings live in `%LOCALAPPDATA%/SDL2XInput/config.json`.

### Running from source

```powershell
pip install -r requirements.txt
python launcher.py                              # graphical interface
python launcher.py --cli --index 0              # terminal mode
python launcher.py --cli --all --hide-original  # every controller, hide the originals
```

CLI options: `--index N [N ...]`, `--all`, `--deadzone`, `--swap-ab`, `--invert-ly`, `--invert-ry`,
`--hide-original`, `--duration SECONDS`, `--version`.

## Tests

End-to-end tests (like the Aurora project) open the real program with a **simulated backend** (fake controllers,
ViGEmBus, HidHide and dialogs), drive it with a script and assert on its log, config and what the virtual pad received.

```powershell
pip install -r requirements-dev.txt
pytest                      # unit + end-to-end
pytest tests/test_e2e_cli.py
```

| Variable | Purpose |
| --- | --- |
| `SDL2XINPUT_FAKE=1` | simulated backend |
| `SDL2XINPUT_FAKE_DEVICES` | `Name:vid:pid[:generic];...` |
| `SDL2XINPUT_DATA` | isolated data directory |
| `SDL2XINPUT_SCRIPT` | UI steps, e.g. `connect:PadA,press:PadA:A,quit` |
| `SDL2XINPUT_LOG=1` | writes `debug.log` |
| `SDL2XINPUT_SKIP_GUI_TESTS=1` | skip tests that open a window (used in CI) |
| `SDL2XINPUT_EXE` / `SDL2XINPUT_CLI_EXE` | test the built window / console executables instead of the source |

## Build

```powershell
python make_icon.py
pyinstaller --onefile --windowed --name SDL2XInput --collect-all vgamepad --collect-all customtkinter --icon assets\icon.ico --version-file version_info.txt --add-data "assets;assets" launcher.py
pyinstaller --onefile --console  --name SDL2XInput-cli --collect-all vgamepad --collect-all customtkinter --icon assets\icon.ico --version-file version_info.txt --add-data "assets;assets" launcher.py
```

## Notes

- Controllers known to SDL use automatic mapping; others fall back to a generic layout
  (buttons 0-9, first hat as D-pad, axes 0-5).
- Uses the 1 ms Windows timer and ~1 kHz polling for low latency.
