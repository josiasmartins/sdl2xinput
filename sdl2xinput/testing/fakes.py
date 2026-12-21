"""Backend simulado: controles, ViGEmBus, HidHide e diálogos de mentira.

Tudo o que o programa "faz" no mundo externo vira uma linha JSON numa pasta de dados isolada:
  virtual.jsonl  o que o Xbox 360 virtual recebeu (pads criados, relatórios, pads removidos)
  hidhide.jsonl  o que o HidHide foi mandado fazer (ocultar, mostrar, instalar)
  dialogs.jsonl  as perguntas que o programa fez ao usuário e o que foi respondido
  vigem.jsonl    a instalação do ViGEmBus
"""
import enum
import json
import os
import time

from ..config import data_dir
from ..converter import XUSB_NAME
from ..devices import Device, without_virtual_pad
from ..sources import DeviceLost, InputState
from .. import vigem


def record(name, **fields):
    line = json.dumps({"t": round(time.time(), 3), **fields}, ensure_ascii=False)
    with open(os.path.join(data_dir(), name), "a", encoding="utf-8") as f:
        f.write(line + "\n")


# ------------------------------------------------------------------ controles simulados
class FakeDevice:
    def __init__(self, name, vid, pid, mapped=True):
        self.name, self.vid, self.pid, self.mapped = name, vid, pid, mapped
        self.plugged = True
        self.buttons = set()
        self.axes = {"lx": 0.0, "ly": 0.0, "rx": 0.0, "ry": 0.0, "lt": 0.0, "rt": 0.0}

    def state(self):
        return InputState(buttons=frozenset(self.buttons), **self.axes)


class FakeSource:
    def __init__(self, device):
        self.device = device
        self.closed = False

    def read(self):
        if not self.device.plugged:
            raise DeviceLost("Controle desconectado")
        return self.device.state()

    def close(self):
        self.closed = True


class FakeWorld:
    """O 'computador' simulado: controles plugados, e se o ViGEmBus e o HidHide estão instalados."""

    def __init__(self):
        self.devices = {}
        for entry in filter(None, os.environ.get("SDL2XINPUT_FAKE_DEVICES", "PadA:057e:2009").split(";")):
            name, vid, pid, *flags = entry.split(":")
            self.devices[name] = FakeDevice(name, int(vid, 16), int(pid, 16), "generic" not in flags)
        self._apply_initial_input(os.environ.get("SDL2XINPUT_FAKE_INPUT", ""))
        self.vigem_mode = os.environ.get("SDL2XINPUT_FAKE_VIGEM", "ok")        # ok | missing | installfail
        self.vigem_installed = self.vigem_mode == "ok"
        self.hidhide_installed = os.environ.get("SDL2XINPUT_FAKE_HIDHIDE", "ok") == "ok"
        self.hidhide_mode = "ok"                                               # ok | blind | installfail

    def _apply_initial_input(self, spec):
        """SDL2XINPUT_FAKE_INPUT="PadA=A+LB,ly=-1,lt=1;PadB=X": botões e eixos já apertados ao abrir (testes do CLI)."""
        for entry in filter(None, spec.split(";")):
            name, _, rest = entry.partition("=")
            dev = self.devices[name]
            for token in filter(None, rest.split(",")):
                if "=" in token:
                    k, v = token.split("=")
                    dev.axes[k] = float(v)
                else:
                    dev.buttons.update(token.split("+"))

    def plugged(self):
        return [d for d in self.devices.values() if d.plugged]

    def list_devices(self):
        return [Device(i, d.name, d.vid, d.pid, d.mapped) for i, d in enumerate(self.plugged())]


# ------------------------------------------------------------------ ViGEmBus simulado
_XUSB_VALUES = {
    "XUSB_GAMEPAD_DPAD_UP": 0x1, "XUSB_GAMEPAD_DPAD_DOWN": 0x2, "XUSB_GAMEPAD_DPAD_LEFT": 0x4,
    "XUSB_GAMEPAD_DPAD_RIGHT": 0x8, "XUSB_GAMEPAD_START": 0x10, "XUSB_GAMEPAD_BACK": 0x20,
    "XUSB_GAMEPAD_LEFT_THUMB": 0x40, "XUSB_GAMEPAD_RIGHT_THUMB": 0x80,
    "XUSB_GAMEPAD_LEFT_SHOULDER": 0x100, "XUSB_GAMEPAD_RIGHT_SHOULDER": 0x200, "XUSB_GAMEPAD_GUIDE": 0x400,
    "XUSB_GAMEPAD_A": 0x1000, "XUSB_GAMEPAD_B": 0x2000, "XUSB_GAMEPAD_X": 0x4000, "XUSB_GAMEPAD_Y": 0x8000,
}
_XUSB_BUTTON = enum.IntFlag("XUSB_BUTTON", _XUSB_VALUES)
_NEUTRAL = {XUSB_NAME[n]: n for n in XUSB_NAME}   # XUSB_GAMEPAD_A -> "A"


class FakePad:
    """Imita vgamepad.VX360Gamepad e registra cada relatório enviado."""
    _next_id = 1

    def __init__(self):
        self.id = FakePad._next_id
        FakePad._next_id += 1
        self._last = None
        self.reset()
        record("virtual.jsonl", ev="connected", pad=self.id)

    def reset(self):
        self.buttons, self.lx, self.ly, self.rx, self.ry, self.lt, self.rt = 0, 0, 0, 0, 0, 0, 0

    def press_button(self, button):
        self.buttons |= int(button)

    def left_joystick(self, x_value, y_value):
        self.lx, self.ly = x_value, y_value

    def right_joystick(self, x_value, y_value):
        self.rx, self.ry = x_value, y_value

    def left_trigger(self, value):
        self.lt = value

    def right_trigger(self, value):
        self.rt = value

    def update(self):
        names = [_NEUTRAL[n] for n, v in _XUSB_VALUES.items() if self.buttons & v]
        report = dict(buttons=sorted(names), lx=self.lx, ly=self.ly, rx=self.rx, ry=self.ry, lt=self.lt, rt=self.rt)
        if report != self._last:  # só registra mudanças, para o arquivo não crescer ~1000 linhas/s
            self._last = report
            record("virtual.jsonl", ev="report", pad=self.id, **report)

    def close(self):
        record("virtual.jsonl", ev="disconnected", pad=self.id)


class FakeVigem:
    """No lugar do módulo vgamepad."""
    XUSB_BUTTON = _XUSB_BUTTON
    VX360Gamepad = FakePad


# ------------------------------------------------------------------ HidHide simulado
class FakeHidHide:
    last_exit_code = None
    last_log = ""

    def __init__(self, world):
        self.world = world
        self.hidden = set()

    def is_installed(self):
        return self.world.hidhide_installed

    def hide(self, vid, pid, app_path):
        if not self.world.hidhide_installed:
            return []
        paths = [] if self.world.hidhide_mode == "blind" else [f"HID\\VID_{vid:04X}&PID_{pid:04X}\\FAKE0"]
        self.hidden.update(paths)
        record("hidhide.jsonl", op="hide", vid=vid, pid=pid, app=app_path, paths=paths)
        return paths

    def unhide(self, paths):
        self.hidden.difference_update(paths)
        record("hidhide.jsonl", op="unhide", paths=list(paths))

    def download_and_install(self, progress=lambda m: None):
        progress("Instalando HidHide (simulado)…")
        record("hidhide.jsonl", op="install", mode=self.world.hidhide_mode)
        if self.world.hidhide_mode == "installfail":
            FakeHidHide.last_exit_code, FakeHidHide.last_log = 1603, "falha simulada"
            return False
        self.world.hidhide_installed = True
        FakeHidHide.last_exit_code = 0
        return True


# ------------------------------------------------------------------ diálogos simulados
class FakeDialogs:
    def __init__(self):
        self.answer = os.environ.get("SDL2XINPUT_FAKE_ANSWER", "yes") != "no"

    def ask(self, title, message):
        record("dialogs.jsonl", kind="ask", title=title, message=message, answer=self.answer)
        return self.answer

    def info(self, title, message):
        record("dialogs.jsonl", kind="info", title=title, message=message)

    def error(self, title, message):
        record("dialogs.jsonl", kind="error", title=title, message=message)


# ------------------------------------------------------------------ o backend completo
class FakeBackend:
    name = "fake"

    def __init__(self):
        self.world = FakeWorld()
        self.hidhide = FakeHidHide(self.world)
        self.dialogs = FakeDialogs()

    def init(self):
        pass

    def list_devices(self, rescan=True):
        return without_virtual_pad(self.world.list_devices())

    def open_source(self, device):
        return FakeSource(self.world.plugged()[device.index])

    def load_vigem(self, ask):
        def importer():
            if not self.world.vigem_installed:
                raise RuntimeError("Error: VIGEM_ERROR_BUS_NOT_FOUND")
            return FakeVigem

        def installer():
            record("vigem.jsonl", op="install", mode=self.world.vigem_mode)
            if self.world.vigem_mode == "installfail":
                return False
            self.world.vigem_installed = True
            return True

        return vigem.load_vigem(ask, importer=importer, installer=installer)

    def app_path(self):
        return "C:\\fake\\SDL2XInput.exe"

    def restart_windows(self, delay_s):
        record("dialogs.jsonl", kind="restart", delay=delay_s)  # nunca reinicia o computador de verdade
