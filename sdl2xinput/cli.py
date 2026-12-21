"""Linha de comando: `--cli` converte no terminal; sem ela abre a interface gráfica."""
import argparse
import sys
import time

from . import __version__
from .backend import get_backend
from .converter import Converter, Options
from .sources import DeviceLost
from .winutil import hires_timer


def build_parser():
    ap = argparse.ArgumentParser(prog="sdl2xinput",
                                 description="Converte controles SDL em Xbox 360 (XInput) virtual")
    ap.add_argument("--cli", action="store_true", help="modo terminal em vez da GUI")
    ap.add_argument("--index", type=int, nargs="+", help="índice(s) do(s) controle(s) (CLI), ex.: --index 0 2")
    ap.add_argument("--all", action="store_true", help="converte todos os controles (CLI)")
    ap.add_argument("--duration", type=float, metavar="SEGUNDOS", help="encerra sozinho depois deste tempo (CLI)")
    ap.add_argument("--deadzone", type=float, default=0.08)
    ap.add_argument("--hide-original", action="store_true", help="oculta o controle original (requer HidHide)")
    ap.add_argument("--swap-ab", action="store_true")
    ap.add_argument("--invert-ly", action="store_true")
    ap.add_argument("--invert-ry", action="store_true")
    ap.add_argument("--version", action="version", version=f"SDL2XInput {__version__}")
    return ap


def _ask_stdin(message):
    return input(message + " [s/N] ").strip().lower() in ("s", "sim", "y", "yes")


def choose_devices(devices, args):
    """Aplica --all / --index sobre a lista de controles encontrados."""
    if args.all:
        return list(devices)
    chosen = []
    for idx in args.index or [0]:
        d = next((d for d in devices if d.index == idx), None)
        if d is None:
            raise SystemExit(f"Índice {idx} inválido. Use os listados acima.")
        chosen.append(d)
    return chosen


def run_cli(args):
    be = get_backend()
    vg = be.load_vigem(ask=_ask_stdin)
    be.init()
    devices = be.list_devices()
    if not devices:
        raise SystemExit("Nenhum controle SDL encontrado.")
    for d in devices:
        print(d.label)
    chosen = choose_devices(devices, args)
    if args.hide_original and not be.hidhide.is_installed():
        raise SystemExit("HidHide não instalado. Use a interface gráfica para instalá-lo.")

    options = Options(args.deadzone, args.swap_ab, args.invert_ly, args.invert_ry)
    convs, hidden = [], set()
    for dev in chosen:
        if args.hide_original:
            paths = be.hidhide.hide(dev.vid, dev.pid, be.app_path())
            hidden.update(paths)
            print(f"Controle original oculto: {dev.name} ({len(paths)} dispositivo(s))")
        c = Converter(vg, be.open_source(dev), options)
        c.start()
        convs.append((dev, c))
        print(f"Convertendo '{dev.name}' -> Xbox 360 virtual #{len(convs)}", flush=True)
    print("Ctrl+C para sair.", flush=True)

    hires_timer(True)
    end = time.monotonic() + args.duration if args.duration else None
    try:
        while end is None or time.monotonic() < end:
            for dev, c in list(convs):
                try:
                    c.poll()
                except DeviceLost:
                    print(f"{dev.name}: desconectado", flush=True)
                    c.stop()
                    convs.remove((dev, c))
            if not convs:
                print("Todos os controles foram desconectados.", flush=True)
                break
            time.sleep(0.001)  # ~1 kHz com o timer de 1 ms ativo
    except KeyboardInterrupt:
        pass
    finally:
        for _, c in convs:
            c.stop()
        if hidden:
            be.hidhide.unhide(list(hidden))
        hires_timer(False)


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.cli:
        run_cli(args)
    else:
        from .gui import run_gui
        run_gui()


if __name__ == "__main__":
    main(sys.argv[1:])
