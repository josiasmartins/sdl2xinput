"""Tudo que o programa usa do mundo externo, num lugar só: controles, driver virtual, HidHide e diálogos.

O backend real usa SDL2, ViGEmBus e HidHide. Com SDL2XINPUT_FAKE=1 o backend simulado (sdl2xinput/testing)
entra no lugar, o que permite testar o programa de ponta a ponta sem controle nem driver."""
import os
import subprocess
import sys

from . import hidhide, vigem
from .dialogs import TkDialogs


class RealBackend:
    name = "real"
    hidhide = hidhide

    def __init__(self):
        self.dialogs = TkDialogs()

    def init(self):
        from . import sdl  # importa o pygame só quando usado (é lento e os testes simulados não precisam)
        sdl.init()

    def list_devices(self, rescan=True):
        from . import sdl
        return sdl.list_devices(rescan)

    def open_source(self, device):
        from . import sdl
        return sdl.open_source(device)

    def load_vigem(self, ask):
        return vigem.load_vigem(ask)

    def app_path(self):
        """Caminho que o HidHide deve liberar para continuar enxergando o controle oculto."""
        return sys.executable

    def restart_windows(self, delay_s):
        subprocess.run(["shutdown", "/r", "/t", str(delay_s), "/c", "SDL2XInput: reiniciando para ativar o HidHide"],
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


_backend = None


def get_backend():
    global _backend
    if _backend is None:
        if os.environ.get("SDL2XINPUT_FAKE"):
            from .testing.fakes import FakeBackend
            _backend = FakeBackend()
        else:
            _backend = RealBackend()
    return _backend
