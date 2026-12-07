"""Interface gráfica moderna (customtkinter) do SDL2XInput, com suporte a vários controles."""
import json
import os
import sys
import time
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk
from PIL import Image

import hidhide
from sdl2xinput import Converter, __version__, hires_timer, load_vigem

BG, CARD, CARD2 = "#0e1015", "#171a21", "#20242d"
ACCENT, ACCENT_H = "#22c55e", "#16a34a"
TEXT, MUTED, DANGER = "#e8eaef", "#8b93a1", "#ef4444"

BTN_NAMES = [("A", "XUSB_GAMEPAD_A"), ("B", "XUSB_GAMEPAD_B"), ("X", "XUSB_GAMEPAD_X"), ("Y", "XUSB_GAMEPAD_Y"),
             ("LB", "XUSB_GAMEPAD_LEFT_SHOULDER"), ("RB", "XUSB_GAMEPAD_RIGHT_SHOULDER"),
             ("LS", "XUSB_GAMEPAD_LEFT_THUMB"), ("RS", "XUSB_GAMEPAD_RIGHT_THUMB"),
             ("Back", "XUSB_GAMEPAD_BACK"), ("Start", "XUSB_GAMEPAD_START"), ("Guide", "XUSB_GAMEPAD_GUIDE"),
             ("↑", "XUSB_GAMEPAD_DPAD_UP"), ("↓", "XUSB_GAMEPAD_DPAD_DOWN"),
             ("←", "XUSB_GAMEPAD_DPAD_LEFT"), ("→", "XUSB_GAMEPAD_DPAD_RIGHT")]


def resource(rel):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


def config_path():
    return os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "SDL2XInput", "config.json")


def load_config():
    try:
        with open(config_path(), encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_config(data):
    try:
        os.makedirs(os.path.dirname(config_path()), exist_ok=True)
        with open(config_path(), "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except OSError:
        pass


def device_keys(devs):
    """Chave estável por controle: (vid, pid, nome, n-ésima ocorrência). Os índices SDL mudam ao plugar/desplugar."""
    seen, out = {}, []
    for d in devs:
        base = (d[3], d[4], d[2])
        n = seen.get(base, 0)
        seen[base] = n + 1
        out.append((base + (n,), d))
    return out


class StickView(tk.Canvas):
    def __init__(self, master, label, size=76, bg=CARD):
        super().__init__(master, width=size, height=size, bg=bg, highlightthickness=0)
        self.size = size
        c = size / 2
        self.create_oval(3, 3, size - 3, size - 3, outline="#343a47", width=2)
        self.create_line(c, 8, c, size - 8, fill="#2b303b")
        self.create_line(8, c, size - 8, c, fill="#2b303b")
        self.dot = self.create_oval(c - 7, c - 7, c + 7, c + 7, fill=ACCENT, outline="")
        self.create_text(c, size - 1, text=label, fill=MUTED, font=("Segoe UI", 7), anchor="s")

    def set(self, x, y):  # x,y em int16; y positivo = cima
        c, r = self.size / 2, self.size / 2 - 12
        px, py = c + x / 32767 * r, c - y / 32767 * r
        self.coords(self.dot, px - 7, py - 7, px + 7, py + 7)


class DeviceCard(ctk.CTkFrame):
    """Um controle de entrada: liga/desliga a conversão e mostra o estado ao vivo."""

    def __init__(self, master, app, key, dev):
        super().__init__(master, fg_color=CARD2, corner_radius=12)
        self.app, self.key, self.dev = app, key, dev
        self.conv, self.hidden = None, []
        self._last_btn = None

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(10, 2))
        t = ctk.CTkFrame(top, fg_color="transparent")
        t.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(t, text=dev[2], text_color=TEXT, anchor="w",
                     font=ctk.CTkFont("Segoe UI", 13, "bold")).pack(anchor="w")
        self.sub = ctk.CTkLabel(t, text=self._sub(), text_color=MUTED, anchor="w",
                                font=ctk.CTkFont("Segoe UI", 11))
        self.sub.pack(anchor="w")
        self.switch = ctk.CTkButton(top, text="Conectar", width=108, height=34, corner_radius=10,
                                    font=ctk.CTkFont("Segoe UI", 13, "bold"), command=self._on_switch)
        self.switch.pack(side="right")
        self._style_btn()

        live = ctk.CTkFrame(self, fg_color="transparent")
        live.pack(fill="x", padx=14, pady=(4, 10))
        self.ls = StickView(live, "L", bg=CARD2)
        self.ls.pack(side="left")
        mid = ctk.CTkFrame(live, fg_color="transparent")
        mid.pack(side="left", fill="x", expand=True, padx=10)
        self.lt = self._bar(mid, "LT")
        self.rt = self._bar(mid, "RT")
        self.btn_lbl = ctk.CTkLabel(mid, text="—", text_color=MUTED, anchor="w", wraplength=150,
                                    font=ctk.CTkFont("Segoe UI", 11, "bold"))
        self.btn_lbl.pack(anchor="w", pady=(4, 0))
        self.rs = StickView(live, "R", bg=CARD2)
        self.rs.pack(side="right")

    def _sub(self):
        return "Entrada " + self.dev[1].split("[")[-1].rstrip("]") + (" · convertendo → Xbox 360 virtual" if self.conv else "")

    def _bar(self, master, label):
        f = ctk.CTkFrame(master, fg_color="transparent")
        f.pack(fill="x", pady=3)
        ctk.CTkLabel(f, text=label, text_color=MUTED, width=24, font=ctk.CTkFont("Segoe UI", 10, "bold")).pack(side="left")
        bar = ctk.CTkProgressBar(f, height=8, progress_color=ACCENT, fg_color=BG)
        bar.set(0)
        bar.pack(side="left", fill="x", expand=True, padx=(4, 0))
        return bar

    def _style_btn(self):
        if self.conv:
            self.switch.configure(text="Desconectar", fg_color=DANGER, hover_color="#dc2626", text_color="white")
        else:
            self.switch.configure(text="Conectar", fg_color=ACCENT, hover_color=ACCENT_H, text_color="#04150a")

    def _on_switch(self):
        if self.conv:
            self.app.stop_card(self)
        else:
            self.app.start_card(self)

    def refresh_state(self):
        self.sub.configure(text=self._sub())
        self._style_btn()
        if not self.conv:
            self.ls.set(0, 0); self.rs.set(0, 0)
            self.lt.set(0); self.rt.set(0)
            self.btn_lbl.configure(text="—", text_color=MUTED)
            self._last_btn = None

    def update_live(self, s):
        self.ls.set(s["lx"], s["ly"])
        self.rs.set(s["rx"], s["ry"])
        self.lt.set(s["lt"] / 255)
        self.rt.set(s["rt"] / 255)
        B = self.conv.B
        active = {int(b) for b in s["buttons"]}
        names = " ".join(n for n, attr in BTN_NAMES if int(getattr(B, attr)) in active)
        if names != self._last_btn:
            self._last_btn = names
            self.btn_lbl.configure(text=names or "—", text_color=ACCENT if names else MUTED)


class App(ctk.CTk):
    def __init__(self, vg):
        super().__init__(fg_color=BG)
        ctk.set_appearance_mode("dark")
        self.title(f"SDL2XInput {__version__}")
        self.geometry("560x780")
        self.minsize(540, 700)
        try:
            self.after(200, lambda: self.iconbitmap(resource("assets/icon.ico")))
        except Exception:
            pass
        self.vg = vg
        self.cards = []
        self.hidden_all = set()   # tudo que ocultamos (inclusive de controles desconectados aguardando voltar)
        self.cfg = load_config()
        self.remembered = {tuple(k) for k in self.cfg.get("remembered", [])}  # controles já usados
        self.paused = set()       # desconectados no botão: não reconectar até serem plugados de novo
        self.looping = False
        self._busy = False
        self._last_ui = 0.0
        self._sig = None

        self._header()
        self._devices_card()
        self._options_card()

        self.status = ctk.CTkLabel(self, text="", text_color=MUTED, font=ctk.CTkFont("Segoe UI", 12),
                                   wraplength=500, justify="center")
        self.status.pack(pady=(4, 12))

        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self._restore_options()
        self.rebuild()
        self.after(500, self.watch)

    # ---------------- layout ----------------
    def _header(self):
        h = ctk.CTkFrame(self, fg_color="transparent")
        h.pack(fill="x", padx=20, pady=(18, 8))
        try:
            img = ctk.CTkImage(Image.open(resource("assets/icon.png")), size=(52, 52))
            ctk.CTkLabel(h, image=img, text="").pack(side="left")
        except Exception:
            pass
        t = ctk.CTkFrame(h, fg_color="transparent")
        t.pack(side="left", padx=12)
        ctk.CTkLabel(t, text="SDL → XInput", text_color=TEXT,
                     font=ctk.CTkFont("Segoe UI", 22, "bold")).pack(anchor="w")
        ctk.CTkLabel(t, text=f"Qualquer controle como Xbox 360  ·  v{__version__}", text_color=MUTED,
                     font=ctk.CTkFont("Segoe UI", 12)).pack(anchor="w")
        self.pill = ctk.CTkLabel(h, text="  ● Parado  ", corner_radius=20, fg_color=CARD2,
                                 text_color=MUTED, font=ctk.CTkFont("Segoe UI", 11, "bold"))
        self.pill.pack(side="right")

    def _devices_card(self):
        c = ctk.CTkFrame(self, fg_color=CARD, corner_radius=14)
        c.pack(fill="both", expand=True, padx=20, pady=6)
        head = ctk.CTkFrame(c, fg_color="transparent")
        head.pack(fill="x", padx=16, pady=(12, 2))
        ctk.CTkLabel(head, text="CONTROLES", text_color=MUTED,
                     font=ctk.CTkFont("Segoe UI", 11, "bold")).pack(side="left")
        ctk.CTkButton(head, text="↻  Atualizar", width=96, height=28, fg_color=CARD2, hover_color="#2a2f3a",
                      font=ctk.CTkFont("Segoe UI", 12), command=lambda: self.rebuild(rescan=True)).pack(side="right")
        self.list = ctk.CTkScrollableFrame(c, fg_color="transparent", height=200)
        self.list.pack(fill="both", expand=True, padx=6, pady=(2, 10))

    def _options_card(self):
        c = ctk.CTkFrame(self, fg_color=CARD, corner_radius=14)
        c.pack(fill="x", padx=20, pady=6)
        ctk.CTkLabel(c, text="OPÇÕES (valem para todos os controles)", text_color=MUTED,
                     font=ctk.CTkFont("Segoe UI", 11, "bold")).pack(anchor="w", padx=16, pady=(12, 4))
        body = ctk.CTkFrame(c, fg_color="transparent")
        body.pack(fill="x", padx=16, pady=(0, 12))
        r = ctk.CTkFrame(body, fg_color="transparent")
        r.pack(fill="x", pady=(0, 6))
        ctk.CTkLabel(r, text="Zona morta", text_color=TEXT, font=ctk.CTkFont("Segoe UI", 13)).pack(side="left")
        self.dz_lbl = ctk.CTkLabel(r, text="8%", text_color=MUTED, width=40)
        self.dz_lbl.pack(side="right")
        self.dz = ctk.CTkSlider(r, from_=0, to=0.5, width=240, progress_color=ACCENT, button_color=ACCENT,
                                button_hover_color=ACCENT_H, command=lambda v: self.dz_lbl.configure(text=f"{v*100:.0f}%"))
        self.dz.set(0.08)
        self.dz.pack(side="right", padx=8)

        def sw(text, command=None):
            s = ctk.CTkSwitch(body, text=text, progress_color=ACCENT, text_color=TEXT,
                              font=ctk.CTkFont("Segoe UI", 13), command=command)
            s.pack(anchor="w", pady=4)
            return s
        self.sw_swap = sw("Trocar A↔B / X↔Y (layout Nintendo)")
        self.sw_ily = sw("Inverter eixo Y esquerdo")
        self.sw_iry = sw("Inverter eixo Y direito")
        self.sw_hide = sw("Ocultar o controle original (usa HidHide)", self.on_hide_toggle)
        self.sw_auto = sw("Reconectar automaticamente controles já usados", self.on_auto_toggle)

    # ---------------- configuração salva ----------------
    def _restore_options(self):
        for s, name, default in ((self.sw_swap, "swap", False), (self.sw_ily, "invert_ly", False),
                                 (self.sw_iry, "invert_ry", False), (self.sw_hide, "hide", False),
                                 (self.sw_auto, "auto", True)):
            if self.cfg.get(name, default):
                s.select()
        dz = self.cfg.get("deadzone", 0.08)
        self.dz.set(dz)
        self.dz_lbl.configure(text=f"{dz*100:.0f}%")

    def save(self):
        self.cfg = {"remembered": sorted((list(k) for k in self.remembered), key=repr),
                    "swap": bool(self.sw_swap.get()), "invert_ly": bool(self.sw_ily.get()),
                    "invert_ry": bool(self.sw_iry.get()), "hide": bool(self.sw_hide.get()),
                    "auto": bool(self.sw_auto.get()), "deadzone": round(self.dz.get(), 3)}
        save_config(self.cfg)

    def on_auto_toggle(self):
        if not self.sw_auto.get():
            self._release_hidden(list(self.hidden_all))  # devolve os que aguardavam reconexão
        self.paused.clear()
        self.save()

    # ---------------- estado ----------------
    def say(self, msg, err=False):
        self.status.configure(text=msg, text_color=DANGER if err else MUTED)
        self.update_idletasks()

    def active(self):
        return [c for c in self.cards if c.conv]

    def _sync_chrome(self):
        n = len(self.active())
        self.pill.configure(text=f"  ● {n} ativo(s)  " if n else "  ● Parado  ",
                            text_color=ACCENT if n else MUTED)

    def rebuild(self, rescan=False):
        """Recria os cartões; conversões em andamento são preservadas (casadas pela chave do controle)."""
        old = {c.key: c for c in self.cards}
        for c in self.cards:
            c.destroy()
        self.cards = []
        devs = Converter.list_devices(rescan=rescan and not any(c.conv for c in old.values()))
        keyed = device_keys(devs)
        for key, dev in keyed:
            card = DeviceCard(self.list, self, key, dev)
            card.pack(fill="x", padx=4, pady=5)
            o = old.pop(key, None)
            if o and o.conv:
                card.conv, card.hidden = o.conv, o.hidden
                card.refresh_state()
            self.cards.append(card)
        for o in old.values():  # controle sumiu enquanto convertia
            if o.conv:
                self._teardown(o, keep_hidden=bool(self.sw_auto.get()))
        if not self.active():
            hires_timer(False)
        if not self.cards:
            ctk.CTkLabel(self.list, text="Nenhum controle encontrado.\nConecte um e clique em Atualizar.",
                         text_color=MUTED, font=ctk.CTkFont("Segoe UI", 12)).pack(pady=30)
            self._empty = self.list.winfo_children()[-1]
        self._sig = [k for k, _ in keyed]
        self._sync_chrome()
        self.say(f"{len(self.cards)} controle(s) encontrado(s)")

    def watch(self):
        """Detecta controles plugados/desplugados e reconecta os já usados."""
        try:
            if not self._busy:
                sig = [k for k, _ in device_keys(Converter.list_devices(rescan=False))]
                if sig != self._sig:
                    self.rebuild()
                self.paused &= set(sig)  # saiu e voltou: pode reconectar
                self.auto_connect()
        except Exception as e:
            self.say(f"Erro ao verificar controles: {e}", True)
        self.after(1000, self.watch)

    def auto_connect(self):
        if not self.sw_auto.get():
            return
        for card in list(self.cards):
            if not card.conv and card.key in self.remembered and card.key not in self.paused:
                if not self.start_card(card, auto=True):
                    self.paused.add(card.key)  # falhou: não insistir até plugar de novo

    # ---------------- HidHide ----------------
    def _ensure_hidhide(self):
        if hidhide.is_installed():
            return True
        if not messagebox.askyesno(
                "Ocultar controle original",
                "Para ocultar o controle original é necessário o driver HidHide (do mesmo autor do ViGEmBus).\n\n"
                "Baixar o instalador oficial do GitHub e instalar agora?\n"
                "(pede permissão de administrador; pode ser preciso reiniciar o Windows)"):
            return False
        def prog(m):
            self.say(m)
            self.update()
        self._busy = True
        try:
            ok = hidhide.download_and_install(prog)
        except Exception as e:
            self.say(f"Falha ao instalar o HidHide: {e}", True)
            return False
        finally:
            self._busy = False
        if not ok:
            extra = f" Log: {hidhide.last_log}" if hidhide.last_log else ""
            self.say(f"O HidHide não foi instalado (código {hidhide.last_exit_code}).{extra} "
                     "Tente de novo e aceite o pedido de administrador.", True)
            return False
        self.say("HidHide instalado. É preciso reiniciar o Windows para ele começar a funcionar.")
        if messagebox.askyesno(
                "HidHide instalado",
                "O HidHide foi instalado com sucesso.\n\nPara ele começar a ocultar o controle original é preciso "
                "REINICIAR o Windows. A sua opção fica salva e passa a valer depois do reinício.\n\n"
                "Reiniciar agora? (o PC reinicia em 30 segundos; salve seu trabalho. Para cancelar: shutdown /a)"):
            import subprocess
            subprocess.run(["shutdown", "/r", "/t", "30", "/c", "SDL2XInput: reiniciando para ativar o HidHide"],
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.say("Reiniciando em 30 segundos…")
        return True

    def on_hide_toggle(self):
        """Aplica/remove o ocultamento nos controles que já estão conectados."""
        if self._busy:
            return
        want = bool(self.sw_hide.get())
        if want and not self._ensure_hidhide():
            self.sw_hide.deselect()
            return
        self.save()
        if not want:  # inclui os controles desconectados que ficaram ocultos aguardando voltar
            for card in self.active():
                card.hidden = []
            self._release_hidden(list(self.hidden_all))
        if not self.active():
            self.say("Ocultar o original: será aplicado ao conectar." if want else "")
            return
        missing = False
        for card in self.active():
            if want and not card.hidden:
                try:
                    paths = hidhide.hide(card.dev[3], card.dev[4], sys.executable)
                except Exception as e:
                    self.say(f"Não foi possível ocultar o original: {e}", True)
                    continue
                self.hidden_all.update(paths)
                card.hidden = paths
                missing |= not paths
        if want and missing:
            self.say("O HidHide não encontrou o controle (reinicie o Windows se acabou de instalar o HidHide).", True)
        else:
            self.say("Controle original oculto" if want else "Controle original visível de novo")

    def _release_hidden(self, paths):
        """Volta a mostrar os dispositivos que nenhum controle ativo ainda precisa ocultar."""
        in_use = {p for c in self.active() for p in c.hidden}
        free = [p for p in paths if p not in in_use]
        if free:
            hidhide.unhide(free)
            self.hidden_all.difference_update(free)

    # ---------------- iniciar / parar ----------------
    def start_card(self, card, auto=False):
        """auto=True: reconexão automática (sem perguntas nem caixas de erro)."""
        if self._busy:
            return False
        devs = Converter.list_devices(rescan=not self.active())
        dev = dict(device_keys(devs)).get(card.key)
        if not dev:
            self.say("Controle não encontrado. Clique em Atualizar.", True)
            return False
        hidden = []
        if self.sw_hide.get():
            if hidhide.is_installed() if auto else self._ensure_hidhide():
                try:
                    hidden = hidhide.hide(dev[3], dev[4], sys.executable)
                except Exception as e:
                    self.say(f"Não foi possível ocultar o original: {e}", True)
                self.hidden_all.update(hidden)
                if not hidden:
                    self.say("Não consegui ocultar o original (reinicie o Windows se acabou de instalar o HidHide). "
                             "Convertendo mesmo assim.", True)
            elif not auto:
                self.sw_hide.deselect()
        conv = Converter(self.vg)
        try:
            conv.open(dev[0])
            conv.start()
        except Exception as e:
            self._release_hidden(hidden)
            if auto:
                self.say(f"{dev[2]}: falha na reconexão automática ({e})", True)
            else:
                messagebox.showerror("SDL2XInput", str(e))
            return False
        card.dev, card.conv, card.hidden = dev, conv, hidden
        self.remembered.add(card.key)
        self.paused.discard(card.key)
        self.save()
        if not self.active() or len(self.active()) == 1:
            hires_timer(True)
        card.refresh_state()
        self._sync_chrome()
        if hidden:
            self.say(f"{dev[2]}: convertendo · original oculto (apps já abertos, como navegador ou Steam, precisam ser reabertos)")
        elif "Não consegui" not in self.status.cget("text"):
            self.say(f"{dev[2]}: convertendo → Xbox 360 virtual")
        if not self.looping:
            self.looping = True
            self.loop()
        return True

    def _teardown(self, card, keep_hidden=False):
        """keep_hidden: controle sumiu e vai ser reconectado; mantê-lo oculto evita que outros apps o abram."""
        conv, hidden = card.conv, card.hidden
        card.conv, card.hidden = None, []
        try:
            conv.stop()
            conv.close_source()
        except Exception:
            pass
        if not keep_hidden:
            self._release_hidden(hidden)

    def stop_card(self, card, msg=None, lost=False):
        """lost=True: o controle caiu (não foi o usuário que pediu para desconectar)."""
        if not card.conv:
            return
        if not lost:
            self.paused.add(card.key)
        self._teardown(card, keep_hidden=lost and bool(self.sw_auto.get()))
        if not self.active():
            hires_timer(False)
        try:
            card.refresh_state()
        except Exception:
            pass
        self._sync_chrome()
        self.say(msg or f"{card.dev[2]}: parado")

    def loop(self):
        cards = self.active()
        if not cards:
            self.looping = False
            return
        dz = self.dz.get()
        swap, ily, iry = bool(self.sw_swap.get()), bool(self.sw_ily.get()), bool(self.sw_iry.get())
        ui = False
        now = time.perf_counter()
        if now - self._last_ui > 0.033:  # UI a ~30 Hz; leitura continua a ~1 kHz
            self._last_ui, ui = now, True
        for card in cards:
            c = card.conv
            c.deadzone, c.swap_ab, c.invert_ly, c.invert_ry = dz, swap, ily, iry
            try:
                s = c.poll()
            except Exception as e:
                self.stop_card(card, f"{card.dev[2]}: parado ({e})", lost=True)
                continue
            if ui and s:
                card.update_live(s)
        self.after(1, self.loop)

    def on_close(self):
        self.save()
        for c in list(self.active()):
            self._teardown(c)
        self._release_hidden(list(self.hidden_all))
        hires_timer(False)
        self.destroy()


def run_gui():
    boot = tk.Tk()
    boot.withdraw()
    try:
        vg = load_vigem(ask=lambda m: messagebox.askyesno("SDL2XInput", m))
    except SystemExit as e:
        messagebox.showerror("SDL2XInput", str(e))
        boot.destroy()
        return
    boot.destroy()
    Converter.init_sdl()
    App(vg).mainloop()


if __name__ == "__main__":
    run_gui()
