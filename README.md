# SDL2XInput

Converts controllers read through SDL2 (DirectInput, generic, PS4, PS5, Switch Pro, ...) into
**virtual Xbox 360 (XInput) controllers** on Windows, using the ViGEmBus driver.
Modern dark UI, **multiple controllers at the same time** (each one gets its own virtual Xbox 360 pad).

## Download

Grab `SDL2XInput.exe` from [Releases](../../releases). No Python required.

- If **ViGEmBus** is not installed, the app offers to install it for you.
- **Hide the original controller** uses [HidHide](https://github.com/nefarius/HidHide), so games only see the
  virtual Xbox 360 pad and not a duplicate. If HidHide is missing, the app offers to download the official
  installer (signature verified) and install it. Windows may ask for a reboot.
  The original controller reappears as soon as you stop the conversion.

## Usage

Each detected controller has its own card with its own **Connect / Disconnect** button, so you choose
exactly which controllers to convert. Options (dead zone, A/B and X/Y swap, Y-axis inversion, hide original) apply to all controllers.
Controllers plugged in or unplugged while the app is running are detected automatically.

## Auto-reconnect

Controllers you have connected before are connected again automatically when they are plugged back in
(or when the app starts). Pressing **Disconnect** keeps a controller off until you unplug and replug it.
You can turn this off in the options. Settings are saved in `%LOCALAPPDATA%/SDL2XInput/config.json`.

## Running from source

```powershell
pip install -r requirements.txt
python sdl2xinput.py                              # graphical interface
python sdl2xinput.py --cli --index 0              # terminal mode (lowest latency)
python sdl2xinput.py --cli --index 0 2            # several controllers
python sdl2xinput.py --cli --all --hide-original  # every controller, hide the originals
```

CLI options: `--index N [N ...]`, `--all`, `--deadzone`, `--swap-ab`, `--invert-ly`, `--invert-ry`, `--hide-original`.

## Building the executables

```powershell
python make_icon.py
pyinstaller --onefile --windowed --name SDL2XInput --collect-all vgamepad --collect-all customtkinter --icon assets\icon.ico --version-file version_info.txt --add-data "assets;assets" sdl2xinput.py
pyinstaller --onefile --console  --name SDL2XInput-cli --collect-all vgamepad --collect-all customtkinter --icon assets\icon.ico --version-file version_info.txt --add-data "assets;assets" sdl2xinput.py
```

## Notes

- Controllers known to SDL use automatic mapping; others fall back to a generic layout
  (buttons 0-9, first hat as D-pad, axes 0-5).
- Uses the 1 ms Windows timer and ~1 kHz polling for low latency.
- The executables are unsigned, so Windows SmartScreen may warn on first run.
