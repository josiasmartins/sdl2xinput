"""Pequenos utilitários do Windows."""
import ctypes


def hires_timer(on):
    """Pede ao Windows resolução de timer de 1 ms (o padrão é ~15,6 ms), para o polling a ~1 kHz."""
    try:
        (ctypes.windll.winmm.timeBeginPeriod if on else ctypes.windll.winmm.timeEndPeriod)(1)
    except Exception:
        pass
