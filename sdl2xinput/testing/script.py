"""Roteiro de ações para os testes de ponta a ponta (SDL2XINPUT_SCRIPT), no estilo do AURORA_SCRIPT.

Passos separados por vírgula; argumentos separados por dois pontos. NOME é o nome do controle simulado.
  connect:NOME / disconnect:NOME     clica no botão Conectar / Desconectar do cartão
  toggle:hide|auto|swap|ily|iry      liga/desliga uma opção
  deadzone:0.2                       muda a zona morta
  refresh                            clica em Atualizar
  plug:NOME / unplug:NOME            liga/desliga o controle (como tirar o cabo)
  press:NOME:BOTAO / release:...     aperta/solta um botão (A, B, LB, UP, ...)
  stick:NOME:left|right:X:Y          move um analógico (-1..1, Y positivo = para baixo)
  trigger:NOME:left|right:V          aperta um gatilho (0..1)
  answer:yes|no                      resposta das próximas perguntas do programa
  hidhide:ok|blind|installfail|missing   comportamento do HidHide simulado
  wait:MS                            espera
  quit                               fecha a janela como o usuário faria
Cada passo grava "act PASSO -> {estado}" no debug.log; no fim, "script done".
"""
import json

from .. import debuglog

STEP_DELAY_MS = 150
START_DELAY_MS = 800


class ScriptRunner:
    def __init__(self, app, backend, script):
        self.app, self.be = app, backend
        self.steps = [s.strip() for s in script.split(",") if s.strip()]

    def start(self):
        self.app.after(START_DELAY_MS, self._next)

    def _next(self):
        if not self.steps:
            debuglog.log("script done")
            return
        step = self.steps.pop(0)
        try:
            wait = self._run(step)
        except Exception as e:  # um passo inválido não pode travar o roteiro em silêncio
            wait = 0
            self._log(step, {"error": f"{type(e).__name__}: {e}"})
            self.app.after(STEP_DELAY_MS, self._next)
            return
        if step == "quit":  # a janela já foi destruída: não há mais estado nem timers
            self._log(step, {})
            debuglog.log("script done")
            return
        # o estado é registrado DEPOIS da espera, para refletir o que aconteceu durante ela
        self.app.after(wait, lambda: self._finish(step))

    def _log(self, step, state):
        debuglog.log(f"act {step} -> {json.dumps(state, ensure_ascii=False)}")

    def _finish(self, step):
        self._log(step, self.app.snapshot())
        self.app.after(STEP_DELAY_MS, self._next)

    def _card(self, name):
        return next(c for c in self.app.cards if c.dev.name == name)

    def _run(self, step):
        app, world = self.app, getattr(self.be, "world", None)
        cmd, *a = step.split(":")
        if cmd == "wait":
            return int(a[0])
        if cmd == "connect":
            card = self._card(a[0])
            if not card.conv:
                card.switch.invoke()
        elif cmd == "disconnect":
            card = self._card(a[0])
            if card.conv:
                card.switch.invoke()
        elif cmd == "toggle":
            {"hide": app.sw_hide, "auto": app.sw_auto, "swap": app.sw_swap,
             "ily": app.sw_ily, "iry": app.sw_iry}[a[0]].toggle()
        elif cmd == "deadzone":
            app.set_deadzone(float(a[0]))
        elif cmd == "refresh":
            app.rebuild(rescan=True)
        elif cmd in ("plug", "unplug"):
            world.devices[a[0]].plugged = cmd == "plug"
        elif cmd == "press":
            world.devices[a[0]].buttons.add(a[1])
        elif cmd == "release":
            world.devices[a[0]].buttons.discard(a[1])
        elif cmd == "stick":
            d = world.devices[a[0]]
            side = "l" if a[1] == "left" else "r"
            d.axes[side + "x"], d.axes[side + "y"] = float(a[2]), float(a[3])
        elif cmd == "trigger":
            world.devices[a[0]].axes["lt" if a[1] == "left" else "rt"] = float(a[2])
        elif cmd == "answer":
            self.be.dialogs.answer = a[0] == "yes"
        elif cmd == "hidhide":
            if a[0] == "missing":
                world.hidhide_installed = False
            else:
                world.hidhide_mode = a[0]
        elif cmd == "quit":
            app.on_close()
        else:
            raise ValueError(f"passo desconhecido: {step}")
        return 0
