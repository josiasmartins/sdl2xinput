"""Interface gráfica moderna (customtkinter) do SDL2XInput."""
import os
import sys
import time
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk
from PIL import Image

import hidhide
from sdl2xinput import Converter, hires_timer, load_vigem

BG, CARD, CARD2 = "#0e1015", "#171a21", "#20242d"
ACCENT, ACCENT_H = "#22c55e", "#16a34a"
TEXT, MUTED, DANGER = "#e8eaef", "#8b93a1", "#ef4444"


def resource(rel):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


class StickView(tk.Canvas):
    def __init__(self, master, label, size=104):
        super().__init__(master, width=size, height=size, bg=CARD2, highlightthickness=0)
        self.size = size
        c = size / 2
        self.create_oval(4, 4, size - 4, size - 4, outline="#343a47", width=2)
        self.create_line(c, 10, c, size - 10, fill="#2b303b")
        self.create_line(10, c, size - 10, c, fill="#2b303b")
        self.dot = self.create_oval(c - 9, c - 9, c + 9, c + 9, fill=ACCENT, outline="")
        self.create_text(c, size - 2, text=label, fill=MUTED, font=("Segoe UI", 8), anchor="s")

    def set(self, x, y):  # x,y em int16; y positivo = cima
        c, r = self.size / 2, self.size / 2 - 16
        px, py = c + x / 32767 * r, c - y / 32767 * r
        self.coords(self.dot, px - 9, py - 9, px + 9, py + 9)


class App(ctk.CTk):
    def __init__(self, vg):
        super().__init__(fg_color=BG)
        ctk.set_appearance_mode("dark")
        self.title("SDL2XInput")
        self.geometry("540x760")
        self.minsize(520, 740)
        try:
            self.after(200, lambda: self.iconbitmap(resource("assets/icon.ico")))
        except Exception:
            pass

        self.conv = Converter(vg)
        self.devices, self.running, self.hidden = [], False, []
        self._last_ui = 0.0
        self._chip_state = {}

        self._header()
        self._device_card()
        self._live_card()
        self._options_card()

        self.btn = ctk.CTkButton(self, text="Iniciar conversão", height=48, corner_radius=12,
                                 fg_color=ACCENT, hover_color=ACCENT_H, text_color="#04150a",
                                 font=ctk.CTkFont("Segoe UI", 15, "bold"), command=self.toggle)
        self.btn.pack(fill="x", padx=20, pady=(6, 8))
        self.status = ctk.CTkLabel(self, text="", text_color=MUTED, font=ctk.CTkFont("Segoe UI", 12),
                                   wraplength=480, justify="center")
        self.status.pack(pady=(0, 12))

        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.refresh()

    # ---------------- layout ----------------
    def _card(self, title):
        f = ctk.CTkFrame(self, fg_color=CARD, corner_radius=14)
        f.pack(fill="x", padx=20, pady=6)
        ctk.CTkLabel(f, text=title.upper(), text_color=MUTED,
                     font=ctk.CTkFont("Segoe UI", 11, "bold")).pack(anchor="w", padx=16, pady=(12, 4))
        return f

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
        ctk.CTkLabel(t, text="Qualquer controle como Xbox 360", text_color=MUTED,
                     font=ctk.CTkFont("Segoe UI", 12)).pack(anchor="w")
        self.pill = ctk.CTkLabel(h, text="  ● Parado  ", corner_radius=20, fg_color=CARD2,
                                 text_color=MUTED, font=ctk.CTkFont("Segoe UI", 11, "bold"))
        self.pill.pack(side="right")

    def _device_card(self):
        c = self._card("Controle de entrada")
        row = ctk.CTkFrame(c, fg_color="transparent")
        row.pack(fill="x", padx=16, pady=(0, 14))
        self.combo = ctk.CTkOptionMenu(row, values=["—"], height=36, fg_color=CARD2, button_color=CARD2,
                                       button_hover_color="#2a2f3a", dropdown_fg_color=CARD2,
                                       text_color=TEXT, font=ctk.CTkFont("Segoe UI", 13))
        self.combo.pack(side="left", fill="x", expand=True)
        ctk.CTkButton(row, text="↻", width=40, height=36, fg_color=CARD2, hover_color="#2a2f3a",
                      font=ctk.CTkFont("Segoe UI", 16), command=self.refresh).pack(side="left", padx=(8, 0))

    def _live_card(self):
        c = self._card("Ao vivo")
        top = ctk.CTkFrame(c, fg_color="transparent")
        top.pack(fill="x", padx=16)
        self.lstick, self.rstick = StickView(top, "L"), StickView(top, "R")
        self.lstick.pack(side="left")
        mid = ctk.CTkFrame(top, fg_color="transparent")
        mid.pack(side="left", fill="x", expand=True, padx=14)
        self.lt = self._trigger(mid, "LT")
        self.rt = self._trigger(mid, "RT")
        self.rstick.pack(side="right")

        chips = ctk.CTkFrame(c, fg_color="transparent")
        chips.pack(fill="x", padx=12, pady=(10, 14))
        B = self.conv.B
        names = [("A", B.XUSB_GAMEPAD_A), ("B", B.XUSB_GAMEPAD_B), ("X", B.XUSB_GAMEPAD_X), ("Y", B.XUSB_GAMEPAD_Y),
                 ("LB", B.XUSB_GAMEPAD_LEFT_SHOULDER), ("RB", B.XUSB_GAMEPAD_RIGHT_SHOULDER),
                 ("LS", B.XUSB_GAMEPAD_LEFT_THUMB), ("RS", B.XUSB_GAMEPAD_RIGHT_THUMB),
                 ("Back", B.XUSB_GAMEPAD_BACK), ("Start", B.XUSB_GAMEPAD_START), ("Guide", B.XUSB_GAMEPAD_GUIDE),
                 ("↑", B.XUSB_GAMEPAD_DPAD_UP), ("↓", B.XUSB_GAMEPAD_DPAD_DOWN),
                 ("←", B.XUSB_GAMEPAD_DPAD_LEFT), ("→", B.XUSB_GAMEPAD_DPAD_RIGHT)]
        self.chips = []
        for i, (n, flag) in enumerate(names):
            lb = ctk.CTkLabel(chips, text=n, width=44, height=26, corner_radius=8, fg_color=CARD2,
                              text_color=MUTED, font=ctk.CTkFont("Segoe UI", 11, "bold"))
            lb.grid(row=i // 8, column=i % 8, padx=3, pady=3)
            self.chips.append((int(flag), lb))
        for k in range(8):
            chips.grid_columnconfigure(k, weight=1)

    def _trigger(self, master, label):
        f = ctk.CTkFrame(master, fg_color="transparent")
        f.pack(fill="x", pady=10)
        ctk.CTkLabel(f, text=label, text_color=MUTED, width=26, font=ctk.CTkFont("Segoe UI", 11, "bold")).pack(side="left")
        bar = ctk.CTkProgressBar(f, height=10, progress_color=ACCENT, fg_color=CARD2)
        bar.set(0)
        bar.pack(side="left", fill="x", expand=True, padx=(6, 0))
        return bar

    def _options_card(self):
        c = self._card("Opções")
        body = ctk.CTkFrame(c, fg_color="transparent")
        body.pack(fill="x", padx=16, pady=(0, 14))
        r = ctk.CTkFrame(body, fg_color="transparent")
        r.pack(fill="x", pady=(0, 8))
        ctk.CTkLabel(r, text="Zona morta", text_color=TEXT, font=ctk.CTkFont("Segoe UI", 13)).pack(side="left")
        self.dz_lbl = ctk.CTkLabel(r, text="8%", text_color=MUTED, width=40)
        self.dz_lbl.pack(side="right")
        self.dz = ctk.CTkSlider(r, from_=0, to=0.5, width=240, progress_color=ACCENT, button_color=ACCENT,
                                button_hover_color=ACCENT_H, command=lambda v: self.dz_lbl.configure(text=f"{v*100:.0f}%"))
        self.dz.set(0.08)
        self.dz.pack(side="right", padx=8)

        def sw(text):
            s = ctk.CTkSwitch(body, text=text, progress_color=ACCENT, text_color=TEXT,
                              font=ctk.CTkFont("Segoe UI", 13))
            s.pack(anchor="w", pady=5)
            return s
        self.sw_swap = sw("Trocar A↔B / X↔Y (layout Nintendo)")
        self.sw_ily = sw("Inverter eixo Y esquerdo")
        self.sw_iry = sw("Inverter eixo Y direito")
        self.sw_hide = sw("Ocultar o controle original (usa HidHide)")
        ctk.CTkLabel(body, text="Jogos veem só o Xbox 360 virtual, sem controle duplicado.",
                     text_color=MUTED, font=ctk.CTkFont("Segoe UI", 11)).pack(anchor="w", padx=46)

    # ---------------- lógica ----------------
    def say(self, msg, err=False):
        self.status.configure(text=msg, text_color=DANGER if err else MUTED)
        self.update_idletasks()

    def set_pill(self, on):
        self.pill.configure(text="  ● Ativo  " if on else "  ● Parado  ",
                            text_color=ACCENT if on else MUTED)

    def refresh(self):
        if self.running:
            return
        self.devices = Converter.list_devices()
        vals = [d[1] for d in self.devices] or ["Nenhum controle encontrado"]
        self.combo.configure(values=vals)
        self.combo.set(vals[0])
        self.say(f"{len(self.devices)} controle(s) encontrado(s)")

    def _selected(self):
        if not self.devices:
            return None
        label = self.combo.get()
        return next((d for d in self.devices if d[1] == label), None)

    def _ensure_hidhide(self):
        if hidhide.is_installed():
            return True
        if not messagebox.askyesno(
                "Ocultar controle original",
                "Para ocultar o controle original é necessário o driver HidHide (do mesmo autor do ViGEmBus).\n\n"
                "Baixar o instalador oficial do GitHub e instalar agora?\n"
                "(pede permissão de administrador; pode ser preciso reiniciar o Windows)"):
            return False
        try:
            ok = hidhide.download_and_install(self.say)
        except Exception as e:
            self.say(f"Falha ao instalar o HidHide: {e}", True)
            return False
        if not ok:
            self.say("HidHide não foi instalado.", True)
            return False
        messagebox.showinfo("HidHide instalado",
                            "HidHide instalado. Se o Windows pediu, reinicie o computador antes de usar a opção de ocultar.")
        return True

    def toggle(self):
        if self.running:
            return self.stop()
        dev = self._selected()
        if not dev:
            messagebox.showinfo("SDL2XInput", "Nenhum controle selecionado.")
            return
        self.hidden = []
        if self.sw_hide.get():
            if self._ensure_hidhide():
                try:
                    self.hidden = hidhide.hide(dev[3], dev[4], sys.executable)
                except Exception as e:
                    self.say(f"Não foi possível ocultar o original: {e}", True)
                if not self.hidden:
                    self.say("Não consegui ocultar o original (reinicie o Windows se acabou de instalar o HidHide). "
                             "Convertendo mesmo assim.", True)
            else:
                self.sw_hide.deselect()
        try:
            self.conv.open(dev[0])
            self.conv.start()
        except Exception as e:
            hidhide.unhide(self.hidden)
            messagebox.showerror("SDL2XInput", str(e))
            return
        self.running = True
        hires_timer(True)
        self.btn.configure(text="Parar conversão", fg_color=DANGER, hover_color="#dc2626", text_color="white")
        self.combo.configure(state="disabled")
        self.set_pill(True)
        if self.hidden:
            self.say("Convertendo → Xbox 360 virtual · controle original oculto")
        elif not self.status.cget("text").startswith("Não consegui"):
            self.say("Convertendo → Xbox 360 virtual")
        self.loop()

    def stop(self, msg="Parado"):
        self.running = False
        self.conv.stop()
        self.conv.close_source()
        if self.hidden:
            hidhide.unhide(self.hidden)
            self.hidden = []
        hires_timer(False)
        self.btn.configure(text="Iniciar conversão", fg_color=ACCENT, hover_color=ACCENT_H, text_color="#04150a")
        self.combo.configure(state="normal")
        self.set_pill(False)
        self.say(msg)

    def loop(self):
        if not self.running:
            return
        c = self.conv
        c.deadzone = self.dz.get()
        c.swap_ab = bool(self.sw_swap.get())
        c.invert_ly, c.invert_ry = bool(self.sw_ily.get()), bool(self.sw_iry.get())
        try:
            s = c.poll()
        except Exception as e:
            self.stop(f"Parado: {e}")
            return
        now = time.perf_counter()
        if s and now - self._last_ui > 0.033:  # UI a ~30 Hz; leitura continua a ~1 kHz
            self._last_ui = now
            self.lstick.set(s["lx"], s["ly"])
            self.rstick.set(s["rx"], s["ry"])
            self.lt.set(s["lt"] / 255)
            self.rt.set(s["rt"] / 255)
            active = {int(b) for b in s["buttons"]}
            for flag, lb in self.chips:
                on = flag in active
                if self._chip_state.get(flag) != on:
                    self._chip_state[flag] = on
                    lb.configure(fg_color=ACCENT if on else CARD2, text_color="#04150a" if on else MUTED)
        self.after(1, self.loop)

    def on_close(self):
        if self.running:
            self.stop()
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

