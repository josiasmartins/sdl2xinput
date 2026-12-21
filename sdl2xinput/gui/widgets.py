"""Componentes visuais: visor de analógico e cartão de um controle."""
import tkinter as tk

import customtkinter as ctk

from .theme import ACCENT, ACCENT_H, ACCENT_TEXT, BG, BUTTON_LABELS, CARD, CARD2, DANGER, DANGER_H, MUTED, TEXT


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

    def set(self, x, y):  # x, y em int16; y positivo = cima
        c, r = self.size / 2, self.size / 2 - 12
        px, py = c + x / 32767 * r, c - y / 32767 * r
        self.coords(self.dot, px - 7, py - 7, px + 7, py + 7)


class DeviceCard(ctk.CTkFrame):
    """Um controle de entrada: botão Conectar/Desconectar e o estado ao vivo."""

    def __init__(self, master, app, key, dev):
        super().__init__(master, fg_color=CARD2, corner_radius=12)
        self.app, self.key, self.dev = app, key, dev
        self.conv, self.hidden = None, []
        self._last_btn = None

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(10, 2))
        t = ctk.CTkFrame(top, fg_color="transparent")
        t.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(t, text=dev.name, text_color=TEXT, anchor="w",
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
        return f"Entrada {self.dev.kind}" + (" · convertendo → Xbox 360 virtual" if self.conv else "")

    def _bar(self, master, label):
        f = ctk.CTkFrame(master, fg_color="transparent")
        f.pack(fill="x", pady=3)
        ctk.CTkLabel(f, text=label, text_color=MUTED, width=24,
                     font=ctk.CTkFont("Segoe UI", 10, "bold")).pack(side="left")
        bar = ctk.CTkProgressBar(f, height=8, progress_color=ACCENT, fg_color=BG)
        bar.set(0)
        bar.pack(side="left", fill="x", expand=True, padx=(4, 0))
        return bar

    def _style_btn(self):
        if self.conv:
            self.switch.configure(text="Desconectar", fg_color=DANGER, hover_color=DANGER_H, text_color="white")
        else:
            self.switch.configure(text="Conectar", fg_color=ACCENT, hover_color=ACCENT_H, text_color=ACCENT_TEXT)

    def _on_switch(self):
        if self.conv:
            self.app.stop_card(self)
        else:
            self.app.start_card(self)

    def refresh_state(self):
        self.sub.configure(text=self._sub())
        self._style_btn()
        if not self.conv:
            self.ls.set(0, 0)
            self.rs.set(0, 0)
            self.lt.set(0)
            self.rt.set(0)
            self.btn_lbl.configure(text="—", text_color=MUTED)
            self._last_btn = None

    def update_live(self, report):
        self.ls.set(report.lx, report.ly)
        self.rs.set(report.rx, report.ry)
        self.lt.set(report.lt / 255)
        self.rt.set(report.rt / 255)
        names = " ".join(BUTTON_LABELS[b] for b in report.buttons)
        if names != self._last_btn:
            self._last_btn = names
            self.btn_lbl.configure(text=names or "—", text_color=ACCENT if names else MUTED)
