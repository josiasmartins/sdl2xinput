"""Janela principal: um cartão por controle, opções globais, reconexão automática e ocultação do original."""
import time

import customtkinter as ctk
from PIL import Image

from .. import __version__, debuglog
from ..config import load_config, save_config
from ..converter import Converter, Options
from ..devices import device_keys
from ..sources import DeviceLost
from ..winutil import hires_timer
from .theme import ACCENT, ACCENT_H, BG, CARD, CARD2, DANGER, MUTED, TEXT, resource
from .widgets import DeviceCard

WATCH_MS = 1000   # de quanto em quanto tempo procura controles novos/sumidos e reconecta
UI_REFRESH_S = 0.033


class App(ctk.CTk):
    def __init__(self, backend, vg):
        super().__init__(fg_color=BG)
        ctk.set_appearance_mode("dark")
        self.title(f"SDL2XInput {__version__}")
        self.geometry("560x780")
        self.minsize(540, 700)
        try:
            self.after(200, lambda: self.iconbitmap(resource("assets/icon.ico")))
        except Exception:
            pass

        self.be, self.vg = backend, vg
        self.hh, self.dialogs = backend.hidhide, backend.dialogs
        self.options = Options()
        self.cards = []
        self.hidden_all = set()   # tudo que ocultamos (inclusive de controles desconectados aguardando voltar)
        self.cfg = load_config()
        self.remembered = {tuple(k) for k in self.cfg.get("remembered", [])}  # controles já usados
        self.paused = set()       # desconectados no botão: não reconectar até serem plugados de novo
        self.looping = False
        self._busy = False        # instalando o HidHide: ignora cliques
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
                                button_hover_color=ACCENT_H, command=self.set_deadzone)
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
        self.set_deadzone(self.cfg.get("deadzone", 0.08))

    def save(self):
        self.cfg = {"remembered": sorted((list(k) for k in self.remembered), key=repr),
                    "swap": bool(self.sw_swap.get()), "invert_ly": bool(self.sw_ily.get()),
                    "invert_ry": bool(self.sw_iry.get()), "hide": bool(self.sw_hide.get()),
                    "auto": bool(self.sw_auto.get()), "deadzone": round(self.dz.get(), 3)}
        save_config(self.cfg)

    def set_deadzone(self, v):
        self.dz.set(v)
        self.dz_lbl.configure(text=f"{self.dz.get()*100:.0f}%")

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

    def snapshot(self):
        """Resumo do estado atual (usado pelo log dos testes)."""
        return {"cards": [c.dev.name for c in self.cards], "active": [c.dev.name for c in self.active()],
                "hidden": sorted(self.hidden_all), "hide": bool(self.sw_hide.get()),
                "auto": bool(self.sw_auto.get()), "paused": sorted(k[2] for k in self.paused),
                "swap": bool(self.sw_swap.get()), "invert_ly": bool(self.sw_ily.get()),
                "invert_ry": bool(self.sw_iry.get()), "deadzone": round(self.dz.get(), 3),
                "pill": self.pill.cget("text").strip(), "status": self.status.cget("text")}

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
        devs = self.be.list_devices(rescan=rescan and not any(c.conv for c in old.values()))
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
                debuglog.log(f"event lost {o.dev.name}")
        if not self.active():
            hires_timer(False)
        if not self.cards:
            ctk.CTkLabel(self.list, text="Nenhum controle encontrado.\nConecte um e clique em Atualizar.",
                         text_color=MUTED, font=ctk.CTkFont("Segoe UI", 12)).pack(pady=30)
        self._sig = [k for k, _ in keyed]
        self._sync_chrome()
        self.say(f"{len(self.cards)} controle(s) encontrado(s)")

    def watch(self):
        """Detecta controles plugados/desplugados e reconecta os já usados."""
        try:
            if not self._busy:
                sig = [k for k, _ in device_keys(self.be.list_devices(rescan=False))]
                if sig != self._sig:
                    self.rebuild()
                self.paused &= set(sig)  # saiu e voltou: pode reconectar
                self.auto_connect()
        except Exception as e:
            self.say(f"Erro ao verificar controles: {e}", True)
        self.after(WATCH_MS, self.watch)

    def auto_connect(self):
        if not self.sw_auto.get():
            return
        for card in list(self.cards):
            if not card.conv and card.key in self.remembered and card.key not in self.paused:
                debuglog.log(f"event auto-connect {card.dev.name}")
                if not self.start_card(card, auto=True):
                    self.paused.add(card.key)  # falhou: não insistir até plugar de novo

    # ---------------- HidHide ----------------
    def _ensure_hidhide(self):
        if self.hh.is_installed():
            return True
        if not self.dialogs.ask(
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
            ok = self.hh.download_and_install(prog)
        except Exception as e:
            self.say(f"Falha ao instalar o HidHide: {e}", True)
            return False
        finally:
            self._busy = False
        if not ok:
            extra = f" Log: {self.hh.last_log}" if self.hh.last_log else ""
            self.say(f"O HidHide não foi instalado (código {self.hh.last_exit_code}).{extra} "
                     "Tente de novo e aceite o pedido de administrador.", True)
            return False
        self.say("HidHide instalado. É preciso reiniciar o Windows para ele começar a funcionar.")
        if self.dialogs.ask(
                "HidHide instalado",
                "O HidHide foi instalado com sucesso.\n\nPara ele começar a ocultar o controle original é preciso "
                "REINICIAR o Windows. A sua opção fica salva e passa a valer depois do reinício.\n\n"
                "Reiniciar agora? (o PC reinicia em 30 segundos; salve seu trabalho. Para cancelar: shutdown /a)"):
            self.be.restart_windows(30)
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
                    paths = self.hh.hide(card.dev.vid, card.dev.pid, self.be.app_path())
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
            self.hh.unhide(free)
            self.hidden_all.difference_update(free)
            debuglog.log(f"event unhide {len(free)}")

    # ---------------- conectar / desconectar ----------------
    def start_card(self, card, auto=False):
        """auto=True: reconexão automática (sem perguntas nem caixas de erro)."""
        if self._busy:
            return False
        devs = self.be.list_devices(rescan=not self.active())
        dev = dict(device_keys(devs)).get(card.key)
        if not dev:
            self.say("Controle não encontrado. Clique em Atualizar.", True)
            return False
        hidden = []
        if self.sw_hide.get():
            if self.hh.is_installed() if auto else self._ensure_hidhide():
                try:
                    hidden = self.hh.hide(dev.vid, dev.pid, self.be.app_path())
                except Exception as e:
                    self.say(f"Não foi possível ocultar o original: {e}", True)
                self.hidden_all.update(hidden)
                if not hidden:
                    self.say("Não consegui ocultar o original (reinicie o Windows se acabou de instalar o HidHide). "
                             "Convertendo mesmo assim.", True)
            elif not auto:
                self.sw_hide.deselect()
        try:
            conv = Converter(self.vg, self.be.open_source(dev), self.options)
            conv.start()
        except Exception as e:
            self._release_hidden(hidden)
            if auto:
                self.say(f"{dev.name}: falha na reconexão automática ({e})", True)
            else:
                self.dialogs.error("SDL2XInput", str(e))
            return False
        card.dev, card.conv, card.hidden = dev, conv, hidden
        self.remembered.add(card.key)
        self.paused.discard(card.key)
        self.save()
        if len(self.active()) == 1:
            hires_timer(True)
        card.refresh_state()
        self._sync_chrome()
        debuglog.log(f"event connect {dev.name} hidden={len(hidden)}")
        if hidden:
            self.say(f"{dev.name}: convertendo · original oculto (apps já abertos, como navegador ou Steam, precisam ser reabertos)")
        elif "Não consegui" not in self.status.cget("text"):
            self.say(f"{dev.name}: convertendo → Xbox 360 virtual")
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
        debuglog.log(f"event {'lost' if lost else 'disconnect'} {card.dev.name}")
        self.say(msg or f"{card.dev.name}: parado")

    def loop(self):
        cards = self.active()
        if not cards:
            self.looping = False
            return
        o = self.options
        o.deadzone, o.swap_ab = self.dz.get(), bool(self.sw_swap.get())
        o.invert_ly, o.invert_ry = bool(self.sw_ily.get()), bool(self.sw_iry.get())
        now = time.perf_counter()
        ui = now - self._last_ui > UI_REFRESH_S  # UI a ~30 Hz; a leitura continua a ~1 kHz
        if ui:
            self._last_ui = now
        for card in cards:
            try:
                report = card.conv.poll()
            except DeviceLost as e:
                self.stop_card(card, f"{card.dev.name}: parado ({e})", lost=True)
                continue
            except Exception as e:
                self.stop_card(card, f"{card.dev.name}: parado ({e})", lost=True)
                continue
            if ui and report:
                card.update_live(report)
        self.after(1, self.loop)

    def on_close(self):
        self.save()
        for c in list(self.active()):
            self._teardown(c)
        self._release_hidden(list(self.hidden_all))
        hires_timer(False)
        debuglog.log("event closed")
        self.destroy()
