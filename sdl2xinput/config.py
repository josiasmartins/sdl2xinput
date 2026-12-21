"""Pasta de dados e configuração salva do programa."""
import json
import os


def data_dir():
    """%LOCALAPPDATA%/SDL2XInput, ou a pasta de SDL2XINPUT_DATA (usada pelos testes para isolar tudo)."""
    d = os.environ.get("SDL2XINPUT_DATA") or os.path.join(
        os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "SDL2XInput")
    os.makedirs(d, exist_ok=True)
    return d


def config_path():
    return os.path.join(data_dir(), "config.json")


def load_config():
    """Lê o config.json; arquivo ausente ou corrompido vira configuração vazia."""
    try:
        with open(config_path(), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_config(data):
    try:
        with open(config_path(), "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except OSError:
        pass
