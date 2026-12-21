"""Fontes de entrada: leem um controle e devolvem um estado normalizado (InputState)."""
from dataclasses import dataclass, field

# Nomes neutros dos botões; o Converter os traduz para o layout Xbox 360.
BUTTONS = ("A", "B", "X", "Y", "LB", "RB", "BACK", "START", "LS", "RS", "GUIDE", "UP", "DOWN", "LEFT", "RIGHT")


class DeviceLost(RuntimeError):
    """O controle foi desconectado."""


@dataclass
class InputState:
    buttons: frozenset = field(default_factory=frozenset)
    lx: float = 0.0   # eixos em [-1, 1]; no SDL, Y positivo = para baixo
    ly: float = 0.0
    rx: float = 0.0
    ry: float = 0.0
    lt: float = 0.0   # gatilhos em [0, 1]
    rt: float = 0.0


class SdlControllerSource:
    """Controle que o SDL conhece (layout de Xbox já mapeado)."""

    def __init__(self, controller):
        import pygame
        self._c, self._p = controller, pygame
        P = pygame
        self._buttons = [
            ("A", P.CONTROLLER_BUTTON_A), ("B", P.CONTROLLER_BUTTON_B),
            ("X", P.CONTROLLER_BUTTON_X), ("Y", P.CONTROLLER_BUTTON_Y),
            ("LB", P.CONTROLLER_BUTTON_LEFTSHOULDER), ("RB", P.CONTROLLER_BUTTON_RIGHTSHOULDER),
            ("BACK", P.CONTROLLER_BUTTON_BACK), ("START", P.CONTROLLER_BUTTON_START),
            ("LS", P.CONTROLLER_BUTTON_LEFTSTICK), ("RS", P.CONTROLLER_BUTTON_RIGHTSTICK),
            ("GUIDE", P.CONTROLLER_BUTTON_GUIDE), ("UP", P.CONTROLLER_BUTTON_DPAD_UP),
            ("DOWN", P.CONTROLLER_BUTTON_DPAD_DOWN), ("LEFT", P.CONTROLLER_BUTTON_DPAD_LEFT),
            ("RIGHT", P.CONTROLLER_BUTTON_DPAD_RIGHT),
        ]

    def read(self):
        P, c = self._p, self._c
        P.event.pump()
        if not c.attached():
            raise DeviceLost("Controle desconectado")
        ax = lambda a: c.get_axis(a) / 32767
        return InputState(
            buttons=frozenset(n for n, b in self._buttons if c.get_button(b)),
            lx=ax(P.CONTROLLER_AXIS_LEFTX), ly=ax(P.CONTROLLER_AXIS_LEFTY),
            rx=ax(P.CONTROLLER_AXIS_RIGHTX), ry=ax(P.CONTROLLER_AXIS_RIGHTY),
            lt=ax(P.CONTROLLER_AXIS_TRIGGERLEFT), rt=ax(P.CONTROLLER_AXIS_TRIGGERRIGHT))

    def close(self):
        try:
            self._c.quit()
        except Exception:
            pass


class SdlJoystickSource:
    """Joystick genérico (sem mapeamento SDL): botões 0-9, primeiro hat como D-pad, eixos 0-5."""

    RAW_BUTTONS = ("A", "B", "X", "Y", "LB", "RB", "BACK", "START", "LS", "RS")

    def __init__(self, joystick):
        import pygame
        self._j, self._p = joystick, pygame

    def read(self):
        j = self._j
        self._p.event.pump()
        try:
            n, na = j.get_numbuttons(), j.get_numaxes()
            pressed = {name for i, name in enumerate(self.RAW_BUTTONS) if i < n and j.get_button(i)}
            if j.get_numhats():
                hx, hy = j.get_hat(0)
                pressed |= {"LEFT"} if hx < 0 else {"RIGHT"} if hx > 0 else set()
                pressed |= {"UP"} if hy > 0 else {"DOWN"} if hy < 0 else set()
            ax = lambda i: j.get_axis(i) if i < na else 0.0
            return InputState(
                buttons=frozenset(pressed), lx=ax(0), ly=ax(1), rx=ax(2), ry=ax(3),
                lt=(ax(4) + 1) / 2 if na > 4 else 0.0, rt=(ax(5) + 1) / 2 if na > 5 else 0.0)
        except self._p.error as e:
            raise DeviceLost(f"Controle desconectado ({e})")

    def close(self):
        pass
