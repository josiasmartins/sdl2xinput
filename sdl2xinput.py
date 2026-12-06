"""
SDL2XInput - converte controles lidos via SDL2 (DirectInput/genéricos) em um
controle Xbox 360 virtual (XInput) usando o driver ViGEmBus.

Requisitos:
    pip install pygame vgamepad
    Driver ViGEmBus: https://github.com/nefarius/ViGEmBus/releases

Uso:
    python sdl2xinput.py            # abre a interface gráfica
    python sdl2xinput.py --cli      # modo terminal (primeiro controle encontrado)
    python sdl2xinput.py --cli --index 1 --deadzone 0.1 --swap-ab
"""
import argparse
import os
import sys
import time

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")  # funciona minimizado

import pygame
from pygame._sdl2 import controller as sdl_ctrl

VIGEM_URL = "https://github.com/nefarius/ViGEmBus/releases"


def _find_msi():
    """Localiza o instalador MSI do ViGEmBus que acompanha o pacote vgamepad."""
    arch = "x64" if sys.maxsize > 2**32 else "x86"
    rel = os.path.join("vgamepad", "win", "vigem", "install", arch)
    bases = [getattr(sys, "_MEIPASS", None)]
    try:
        import importlib.util
        spec = importlib.util.find_spec("vgamepad")
        if spec and spec.submodule_search_locations:
            bases.append(os.path.dirname(list(spec.submodule_search_locations)[0]))
    except Exception:
        pass
    for base in filter(None, bases):
        d = os.path.join(base, rel)
        if os.path.isdir(d):
            for f in os.listdir(d):
                if f.lower().endswith(".msi"):
                    return os.path.join(d, f)
    return None


def install_vigem():
    """Instala o ViGEmBus pedindo elevação (UAC). Retorna True se o instalador terminou bem."""
    import subprocess
    msi = _find_msi()
    if not msi:
        return False
    cmd = (f"$p = Start-Process msiexec -ArgumentList '/i','\"{msi}\"','/passive','/norestart' "
           "-Verb RunAs -Wait -PassThru; exit $p.ExitCode")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd],
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:
        return False
    return r.returncode in (0, 3010)  # 3010 = instalado, precisa reiniciar


def load_vigem(ask=None, notify=None):
    """Importa o vgamepad; se o driver faltar, oferece instalar o ViGEmBus.
    ask(msg)->bool pergunta ao usuário; notify(msg) mostra um aviso."""
    ask = ask or (lambda m: input(m + " [s/N] ").strip().lower() in ("s", "sim", "y", "yes"))
    notify = notify or print

    def attempt():
        import vgamepad as vg
        return vg

    try:
        return attempt()
    except RuntimeError as e:
        if "BUS_NOT_FOUND" not in str(e):
            raise
    if not ask("O driver ViGEmBus (necessário para criar o controle Xbox virtual) "
               "não está instalado.\nInstalar agora? (pede permissão de administrador)"):
        raise SystemExit("ViGEmBus é obrigatório. Instale manualmente em " + VIGEM_URL)
    if not install_vigem():
        raise SystemExit("A instalação do ViGEmBus falhou ou foi cancelada.\n"
                         "Instale manualmente em " + VIGEM_URL)
    try:
        return attempt()
    except RuntimeError:
        raise SystemExit("ViGEmBus instalado, mas é preciso REINICIAR o Windows. "
                         "Reinicie e abra o programa de novo.")


def hires_timer(on):
    """Pede ao Windows resolução de timer de 1 ms (padrão é ~15,6 ms)."""
    try:
        import ctypes
        (ctypes.windll.winmm.timeBeginPeriod if on else ctypes.windll.winmm.timeEndPeriod)(1)
    except Exception:
        pass


class Converter:
    """Lê um controle via SDL2 e espelha o estado em um Xbox 360 virtual."""

    def __init__(self, vg, deadzone=0.08, swap_ab=False, invert_ly=False, invert_ry=False):
        self.vg = vg
        self.B = vg.XUSB_BUTTON
        self.pad = None
        self.src = None          # Controller (mapeado) ou Joystick (genérico)
        self.mapped = False
        self.deadzone = deadzone
        self.swap_ab = swap_ab
        self.invert_ly = invert_ly
        self.invert_ry = invert_ry
        self.state = {}          # último estado, para a GUI
        P = pygame
        self.btn_map = [
            (P.CONTROLLER_BUTTON_A, self.B.XUSB_GAMEPAD_A),
            (P.CONTROLLER_BUTTON_B, self.B.XUSB_GAMEPAD_B),
            (P.CONTROLLER_BUTTON_X, self.B.XUSB_GAMEPAD_X),
            (P.CONTROLLER_BUTTON_Y, self.B.XUSB_GAMEPAD_Y),
            (P.CONTROLLER_BUTTON_LEFTSHOULDER, self.B.XUSB_GAMEPAD_LEFT_SHOULDER),
            (P.CONTROLLER_BUTTON_RIGHTSHOULDER, self.B.XUSB_GAMEPAD_RIGHT_SHOULDER),
            (P.CONTROLLER_BUTTON_BACK, self.B.XUSB_GAMEPAD_BACK),
            (P.CONTROLLER_BUTTON_START, self.B.XUSB_GAMEPAD_START),
            (P.CONTROLLER_BUTTON_LEFTSTICK, self.B.XUSB_GAMEPAD_LEFT_THUMB),
            (P.CONTROLLER_BUTTON_RIGHTSTICK, self.B.XUSB_GAMEPAD_RIGHT_THUMB),
            (P.CONTROLLER_BUTTON_GUIDE, self.B.XUSB_GAMEPAD_GUIDE),
            (P.CONTROLLER_BUTTON_DPAD_UP, self.B.XUSB_GAMEPAD_DPAD_UP),
            (P.CONTROLLER_BUTTON_DPAD_DOWN, self.B.XUSB_GAMEPAD_DPAD_DOWN),
            (P.CONTROLLER_BUTTON_DPAD_LEFT, self.B.XUSB_GAMEPAD_DPAD_LEFT),
            (P.CONTROLLER_BUTTON_DPAD_RIGHT, self.B.XUSB_GAMEPAD_DPAD_RIGHT),
        ]
        # Layout genérico (joystick sem mapeamento SDL): índice do botão -> XUSB
        self.raw_btns = [
            self.B.XUSB_GAMEPAD_A, self.B.XUSB_GAMEPAD_B, self.B.XUSB_GAMEPAD_X,
            self.B.XUSB_GAMEPAD_Y, self.B.XUSB_GAMEPAD_LEFT_SHOULDER,
            self.B.XUSB_GAMEPAD_RIGHT_SHOULDER, self.B.XUSB_GAMEPAD_BACK,
            self.B.XUSB_GAMEPAD_START, self.B.XUSB_GAMEPAD_LEFT_THUMB,
            self.B.XUSB_GAMEPAD_RIGHT_THUMB,
        ]

    # ---------- dispositivos ----------
    @staticmethod
    def init_sdl():
        pygame.display.init()
        pygame.joystick.init()
        sdl_ctrl.init()

    @staticmethod
    def list_devices():
        pygame.joystick.quit()
        pygame.joystick.init()
        out = []
        for i in range(pygame.joystick.get_count()):
            name = pygame.joystick.Joystick(i).get_name()
            kind = "mapeado" if sdl_ctrl.is_controller(i) else "genérico"
            out.append((i, f"{i}: {name} [{kind}]", name))
        return out

    def open(self, index):
        self.close_source()
        self.mapped = sdl_ctrl.is_controller(index)
        self.src = sdl_ctrl.Controller(index) if self.mapped else pygame.joystick.Joystick(index)
        if not self.src:
            raise RuntimeError("Não foi possível abrir o controle")

    def close_source(self):
        if self.src is not None and self.mapped:
            try:
                self.src.quit()
            except Exception:
                pass
        self.src = None

    def start(self):
        if self.pad is None:
            self.pad = self.vg.VX360Gamepad()

    def stop(self):
        if self.pad is not None:
            self.pad.reset()
            self.pad.update()
            self.pad = None

    # ---------- conversão ----------
    def _axis(self, v, invert=False):
        """v em [-1,1] -> int16 com deadzone radial já aplicada fora."""
        v = max(-1.0, min(1.0, v))
        if invert:
            v = -v
        return int(v * 32767)

    def _stick(self, x, y):
        dz = self.deadzone
        mag = (x * x + y * y) ** 0.5
        if mag < dz:
            return 0.0, 0.0
        scale = (min(mag, 1.0) - dz) / (1.0 - dz) / mag
        return x * scale, y * scale

    def poll(self):
        """Lê o controle de origem e atualiza o Xbox virtual. Retorna dict de estado."""
        if self.src is None or self.pad is None:
            return {}
        pygame.event.pump()
        buttons = []
        if self.mapped:
            c = self.src
            if not c.attached():
                raise RuntimeError("Controle desconectado")
            for sdl_b, x_b in self.btn_map:
                if c.get_button(sdl_b):
                    buttons.append(x_b)
            lx, ly = c.get_axis(pygame.CONTROLLER_AXIS_LEFTX) / 32767, c.get_axis(pygame.CONTROLLER_AXIS_LEFTY) / 32767
            rx, ry = c.get_axis(pygame.CONTROLLER_AXIS_RIGHTX) / 32767, c.get_axis(pygame.CONTROLLER_AXIS_RIGHTY) / 32767
            lt = c.get_axis(pygame.CONTROLLER_AXIS_TRIGGERLEFT) / 32767
            rt = c.get_axis(pygame.CONTROLLER_AXIS_TRIGGERRIGHT) / 32767
        else:
            j = self.src
            n = j.get_numbuttons()
            for i, x_b in enumerate(self.raw_btns):
                if i < n and j.get_button(i):
                    buttons.append(x_b)
            if j.get_numhats():
                hx, hy = j.get_hat(0)
                if hx < 0: buttons.append(self.B.XUSB_GAMEPAD_DPAD_LEFT)
                if hx > 0: buttons.append(self.B.XUSB_GAMEPAD_DPAD_RIGHT)
                if hy > 0: buttons.append(self.B.XUSB_GAMEPAD_DPAD_UP)
                if hy < 0: buttons.append(self.B.XUSB_GAMEPAD_DPAD_DOWN)
            na = j.get_numaxes()
            ax = lambda i: j.get_axis(i) if i < na else 0.0
            lx, ly, rx, ry = ax(0), ax(1), ax(2), ax(3)
            lt, rt = (ax(4) + 1) / 2 if na > 4 else 0.0, (ax(5) + 1) / 2 if na > 5 else 0.0

        if self.swap_ab:  # troca A/B e X/Y (layout Nintendo)
            sw = {self.B.XUSB_GAMEPAD_A: self.B.XUSB_GAMEPAD_B, self.B.XUSB_GAMEPAD_B: self.B.XUSB_GAMEPAD_A,
                  self.B.XUSB_GAMEPAD_X: self.B.XUSB_GAMEPAD_Y, self.B.XUSB_GAMEPAD_Y: self.B.XUSB_GAMEPAD_X}
            buttons = [sw.get(b, b) for b in buttons]

        lx, ly = self._stick(lx, ly)
        rx, ry = self._stick(rx, ry)
        # SDL: Y positivo = baixo. XInput: Y positivo = cima. Por isso inverte por padrão.
        ly_i = self._axis(ly, invert=not self.invert_ly)
        ry_i = self._axis(ry, invert=not self.invert_ry)
        lx_i, rx_i = self._axis(lx), self._axis(rx)
        lt_i, rt_i = int(max(0.0, min(1.0, lt)) * 255), int(max(0.0, min(1.0, rt)) * 255)

        pad = self.pad
        pad.reset()
        for b in buttons:
            pad.press_button(b)
        pad.left_joystick(lx_i, ly_i)
        pad.right_joystick(rx_i, ry_i)
        pad.left_trigger(lt_i)
        pad.right_trigger(rt_i)
        pad.update()
        self.state = {"buttons": buttons, "lx": lx_i, "ly": ly_i, "rx": rx_i, "ry": ry_i, "lt": lt_i, "rt": rt_i}
        return self.state


# ---------------------------------------------------------------- CLI
def run_cli(args):
    vg = load_vigem()
    Converter.init_sdl()
    devs = Converter.list_devices()
    if not devs:
        raise SystemExit("Nenhum controle SDL encontrado.")
    for _, label, _ in devs:
        print(label)
    conv = Converter(vg, args.deadzone, args.swap_ab, args.invert_ly, args.invert_ry)
    conv.open(args.index)
    conv.start()
    print(f"Convertendo '{devs[args.index][2]}' -> Xbox 360 virtual. Ctrl+C para sair.")
    hires_timer(True)
    try:
        while True:
            conv.poll()
            time.sleep(0.001)  # ~1 kHz com o timer de 1 ms ativo
    except KeyboardInterrupt:
        pass
    finally:
        conv.stop()
        hires_timer(False)


# ---------------------------------------------------------------- GUI
def run_gui():
    import tkinter as tk
    from tkinter import ttk, messagebox

    boot = tk.Tk(); boot.withdraw()
    try:
        vg = load_vigem(ask=lambda m: messagebox.askyesno("SDL2XInput", m))
    except SystemExit as e:
        messagebox.showerror("SDL2XInput", str(e))
        boot.destroy()
        return
    boot.destroy()

    Converter.init_sdl()
    hires_timer(True)
    root = tk.Tk()
    root.title("SDL → XInput (Xbox 360)")
    root.geometry("440x420")
    conv = Converter(vg)
    devices = []
    running = {"on": False}

    frm = ttk.Frame(root, padding=12)
    frm.pack(fill="both", expand=True)

    ttk.Label(frm, text="Controle de entrada (SDL):").pack(anchor="w")
    row = ttk.Frame(frm); row.pack(fill="x", pady=4)
    combo = ttk.Combobox(row, state="readonly")
    combo.pack(side="left", fill="x", expand=True)

    def refresh():
        nonlocal devices
        if running["on"]:
            return
        devices = Converter.list_devices()
        combo["values"] = [d[1] for d in devices]
        if devices:
            combo.current(0)
        else:
            combo.set("")
        status.set(f"{len(devices)} controle(s) encontrado(s)")

    ttk.Button(row, text="Atualizar", command=refresh).pack(side="left", padx=(6, 0))

    opt = ttk.LabelFrame(frm, text="Opções", padding=8); opt.pack(fill="x", pady=8)
    dz = tk.DoubleVar(value=0.08)
    swap = tk.BooleanVar(); ily = tk.BooleanVar(); iry = tk.BooleanVar()
    ttk.Label(opt, text="Zona morta").grid(row=0, column=0, sticky="w")
    ttk.Scale(opt, from_=0, to=0.5, variable=dz, length=200).grid(row=0, column=1, padx=8)
    ttk.Checkbutton(opt, text="Trocar A↔B / X↔Y (layout Nintendo)", variable=swap).grid(row=1, column=0, columnspan=2, sticky="w")
    ttk.Checkbutton(opt, text="Inverter eixo Y esquerdo", variable=ily).grid(row=2, column=0, columnspan=2, sticky="w")
    ttk.Checkbutton(opt, text="Inverter eixo Y direito", variable=iry).grid(row=3, column=0, columnspan=2, sticky="w")

    live = tk.StringVar(value="—")
    ttk.Label(frm, textvariable=live, font=("Consolas", 9), justify="left").pack(anchor="w", pady=6)
    status = tk.StringVar()
    ttk.Label(frm, textvariable=status, foreground="#555").pack(anchor="w")

    btn = ttk.Button(frm, text="Iniciar")
    btn.pack(fill="x", pady=8)

    def loop():
        if not running["on"]:
            return
        conv.deadzone, conv.swap_ab = dz.get(), swap.get()
        conv.invert_ly, conv.invert_ry = ily.get(), iry.get()
        try:
            s = conv.poll()
        except Exception as e:
            toggle(force_stop=True)
            status.set(f"Parado: {e}")
            return
        names = [str(b).split(".")[-1].replace("XUSB_GAMEPAD_", "") for b in s.get("buttons", [])]
        live.set(f"L ({s['lx']:6d},{s['ly']:6d})  R ({s['rx']:6d},{s['ry']:6d})\n"
                 f"LT {s['lt']:3d}  RT {s['rt']:3d}\nBotões: {', '.join(names) or '-'}")
        root.after(1, loop)

    def toggle(force_stop=False):
        if running["on"] or force_stop:
            running["on"] = False
            conv.stop(); conv.close_source()
            btn.config(text="Iniciar"); combo.config(state="readonly")
            if not force_stop:
                status.set("Parado")
            return
        if not devices or combo.current() < 0:
            messagebox.showinfo("SDL2XInput", "Nenhum controle selecionado.")
            return
        try:
            conv.open(devices[combo.current()][0])
            conv.start()
        except Exception as e:
            messagebox.showerror("SDL2XInput", str(e)); return
        running["on"] = True
        btn.config(text="Parar"); combo.config(state="disabled")
        status.set("Convertendo → Xbox 360 virtual")
        loop()

    btn.config(command=toggle)

    def on_close():
        running["on"] = False
        conv.stop(); conv.close_source()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    refresh()
    root.mainloop()


def main():
    ap = argparse.ArgumentParser(description="Converte controles SDL em Xbox 360 (XInput) virtual")
    ap.add_argument("--cli", action="store_true", help="modo terminal em vez da GUI")
    ap.add_argument("--index", type=int, default=0, help="índice do controle (CLI)")
    ap.add_argument("--deadzone", type=float, default=0.08)
    ap.add_argument("--swap-ab", action="store_true")
    ap.add_argument("--invert-ly", action="store_true")
    ap.add_argument("--invert-ry", action="store_true")
    args = ap.parse_args()
    run_cli(args) if args.cli else run_gui()


if __name__ == "__main__":
    main()
