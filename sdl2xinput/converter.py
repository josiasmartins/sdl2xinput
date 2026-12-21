"""Conversão do estado de um controle (InputState) para um relatório Xbox 360 e envio ao pad virtual."""
from dataclasses import dataclass, field

from .sources import BUTTONS

# nome neutro do botão -> constante de vgamepad.XUSB_BUTTON
XUSB_NAME = {
    "A": "XUSB_GAMEPAD_A", "B": "XUSB_GAMEPAD_B", "X": "XUSB_GAMEPAD_X", "Y": "XUSB_GAMEPAD_Y",
    "LB": "XUSB_GAMEPAD_LEFT_SHOULDER", "RB": "XUSB_GAMEPAD_RIGHT_SHOULDER",
    "BACK": "XUSB_GAMEPAD_BACK", "START": "XUSB_GAMEPAD_START",
    "LS": "XUSB_GAMEPAD_LEFT_THUMB", "RS": "XUSB_GAMEPAD_RIGHT_THUMB", "GUIDE": "XUSB_GAMEPAD_GUIDE",
    "UP": "XUSB_GAMEPAD_DPAD_UP", "DOWN": "XUSB_GAMEPAD_DPAD_DOWN",
    "LEFT": "XUSB_GAMEPAD_DPAD_LEFT", "RIGHT": "XUSB_GAMEPAD_DPAD_RIGHT",
}
assert set(XUSB_NAME) == set(BUTTONS)

# layout Nintendo: A/B e X/Y trocados
NINTENDO_SWAP = {"A": "B", "B": "A", "X": "Y", "Y": "X"}


@dataclass
class Options:
    """Opções de conversão, compartilhadas por todos os controles."""
    deadzone: float = 0.08
    swap_ab: bool = False
    invert_ly: bool = False
    invert_ry: bool = False


@dataclass
class Report:
    """O que vai para o Xbox 360 virtual: eixos em int16, gatilhos em 0..255."""
    buttons: list = field(default_factory=list)
    lx: int = 0
    ly: int = 0
    rx: int = 0
    ry: int = 0
    lt: int = 0
    rt: int = 0


def apply_deadzone(x, y, deadzone):
    """Zona morta radial, reescalada para que a borda dela vire 0 e o máximo continue sendo 1."""
    mag = (x * x + y * y) ** 0.5
    if mag == 0.0 or mag < deadzone:  # mag == 0 cobre a zona morta em 0% com o analógico parado
        return 0.0, 0.0
    scale = (min(mag, 1.0) - deadzone) / (1.0 - deadzone) / mag
    return x * scale, y * scale


def to_int16(v, invert=False):
    v = max(-1.0, min(1.0, v))
    return int((-v if invert else v) * 32767)


def to_trigger(v):
    return int(max(0.0, min(1.0, v)) * 255)


def convert(state, options):
    """InputState (convenção SDL) -> Report (convenção XInput)."""
    buttons = [NINTENDO_SWAP.get(b, b) if options.swap_ab else b for b in state.buttons]
    lx, ly = apply_deadzone(state.lx, state.ly, options.deadzone)
    rx, ry = apply_deadzone(state.rx, state.ry, options.deadzone)
    # SDL: Y positivo = baixo. XInput: Y positivo = cima. Por isso o Y é invertido por padrão
    # e a opção "inverter" desfaz essa inversão.
    return Report(
        buttons=sorted(buttons, key=BUTTONS.index),
        lx=to_int16(lx), ly=to_int16(ly, invert=not options.invert_ly),
        rx=to_int16(rx), ry=to_int16(ry, invert=not options.invert_ry),
        lt=to_trigger(state.lt), rt=to_trigger(state.rt))


class Converter:
    """Liga uma fonte de entrada a um Xbox 360 virtual."""

    def __init__(self, vg, source, options=None):
        self.vg, self.source = vg, source
        self.options = options or Options()
        self.pad = None

    def start(self):
        if self.pad is None:
            self.pad = self.vg.VX360Gamepad()

    def stop(self):
        if self.pad is not None:
            self.pad.reset()
            self.pad.update()
            close = getattr(self.pad, "close", None)  # só o pad simulado tem; o real some ao ser descartado
            if close:
                close()
            self.pad = None
        self.source.close()

    def poll(self):
        """Lê a fonte e atualiza o pad. Levanta DeviceLost se o controle sumiu."""
        if self.pad is None:
            return None
        report = convert(self.source.read(), self.options)
        B, pad = self.vg.XUSB_BUTTON, self.pad
        pad.reset()
        for b in report.buttons:
            pad.press_button(getattr(B, XUSB_NAME[b]))
        pad.left_joystick(report.lx, report.ly)
        pad.right_joystick(report.rx, report.ry)
        pad.left_trigger(report.lt)
        pad.right_trigger(report.rt)
        pad.update()
        return report
