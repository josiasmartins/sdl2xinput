"""Log de depuração (debug.log), ligado por SDL2XINPUT_LOG=1. Os testes de ponta a ponta leem este arquivo."""
import os

from .config import data_dir


def enabled():
    return bool(os.environ.get("SDL2XINPUT_LOG"))


def log(msg):
    if not enabled():
        return
    try:
        with open(os.path.join(data_dir(), "debug.log"), "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    except OSError:
        pass
