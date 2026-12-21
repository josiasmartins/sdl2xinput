"""Acesso ao SDL2 (via pygame): inicialização, lista de controles e abertura de cada um."""
import os

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")  # funciona com a janela minimizada

import pygame
from pygame._sdl2 import controller as sdl_ctrl

from .devices import Device, without_virtual_pad
from .sources import SdlControllerSource, SdlJoystickSource


def init():
    pygame.display.init()
    pygame.joystick.init()
    sdl_ctrl.init()


def _vid_pid(index):
    """VID/PID do dispositivo via SDL2 (o pygame não expõe)."""
    try:
        import ctypes
        sdl = ctypes.CDLL(os.path.join(os.path.dirname(pygame.__file__), "SDL2.dll"))
        sdl.SDL_JoystickGetDeviceVendor.restype = ctypes.c_uint16
        sdl.SDL_JoystickGetDeviceProduct.restype = ctypes.c_uint16
        return sdl.SDL_JoystickGetDeviceVendor(index), sdl.SDL_JoystickGetDeviceProduct(index)
    except Exception:
        return None, None


def list_devices(rescan=True):
    """rescan=False preserva controles já abertos (reiniciar o subsistema os fecharia)."""
    if rescan:
        pygame.joystick.quit()
        pygame.joystick.init()
    else:
        pygame.event.pump()
    out = []
    for i in range(pygame.joystick.get_count()):
        vid, pid = _vid_pid(i)
        out.append(Device(i, pygame.joystick.Joystick(i).get_name(), vid, pid, sdl_ctrl.is_controller(i)))
    return without_virtual_pad(out)


def open_source(device):
    if device.mapped:
        return SdlControllerSource(sdl_ctrl.Controller(device.index))
    return SdlJoystickSource(pygame.joystick.Joystick(device.index))
