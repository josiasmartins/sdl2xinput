"""Conversão SDL -> Xbox 360: botões, D-pad, eixos, zona morta, gatilhos e opções (sem janela, sem driver)."""
import pytest

from sdl2xinput.converter import Converter, Options, apply_deadzone, convert, to_int16, to_trigger
from sdl2xinput.sources import BUTTONS, DeviceLost, InputState, SdlJoystickSource
from sdl2xinput.testing.fakes import FakeDevice, FakeSource, FakeVigem

OPT = Options(deadzone=0.0)


def S(**kw):
    kw["buttons"] = frozenset(kw.get("buttons", ()))
    return InputState(**kw)


@pytest.mark.parametrize("name", BUTTONS)
def test_every_button_is_forwarded(name):
    assert convert(S(buttons=[name]), OPT).buttons == [name]


def test_several_buttons_at_once_keep_a_stable_order():
    assert convert(S(buttons=["RB", "A", "UP"]), OPT).buttons == ["A", "RB", "UP"]


def test_no_input_is_neutral():
    r = convert(S(), Options())
    assert (r.buttons, r.lx, r.ly, r.rx, r.ry, r.lt, r.rt) == ([], 0, 0, 0, 0, 0, 0)


def test_sdl_y_axis_is_flipped_to_xinput():
    assert convert(S(ly=-1.0, ry=-1.0), OPT).ly == 32767    # SDL: para cima é negativo
    assert convert(S(ly=-1.0, ry=-1.0), OPT).ry == 32767
    assert convert(S(ly=1.0), OPT).ly == -32767


def test_x_axis_is_not_flipped():
    r = convert(S(lx=1.0, rx=-1.0), OPT)
    assert (r.lx, r.rx) == (32767, -32767)


def test_invert_options_undo_the_flip_per_stick():
    r = convert(S(ly=-1.0, ry=-1.0), Options(0.0, invert_ly=True))
    assert (r.ly, r.ry) == (-32767, 32767)
    r = convert(S(ly=-1.0, ry=-1.0), Options(0.0, invert_ry=True))
    assert (r.ly, r.ry) == (32767, -32767)


def test_swap_ab_xy_nintendo_layout():
    swap = Options(0.0, swap_ab=True)
    assert convert(S(buttons=["A"]), swap).buttons == ["B"]
    assert convert(S(buttons=["B"]), swap).buttons == ["A"]
    assert convert(S(buttons=["X"]), swap).buttons == ["Y"]
    assert convert(S(buttons=["Y"]), swap).buttons == ["X"]
    assert convert(S(buttons=["LB", "UP"]), swap).buttons == ["LB", "UP"]  # o resto não muda


def test_triggers_scale_to_0_255_and_clamp():
    r = convert(S(lt=1.0, rt=0.5), OPT)
    assert (r.lt, r.rt) == (255, 127)
    r = convert(S(lt=2.0, rt=-1.0), OPT)
    assert (r.lt, r.rt) == (255, 0)


def test_axis_values_are_clamped_to_int16():
    assert to_int16(5.0) == 32767 and to_int16(-5.0) == -32767
    assert to_trigger(0.0) == 0


def test_deadzone_swallows_small_movements():
    assert apply_deadzone(0.05, 0.05, 0.1) == (0.0, 0.0)
    r = convert(S(lx=0.05, ly=0.05), Options(deadzone=0.1))
    assert (r.lx, r.ly) == (0, 0)


def test_deadzone_is_radial_not_per_axis():
    # (0.09, 0.09) tem módulo 0.127 > 0.1, então passa; um zona morta por eixo o cortaria
    x, y = apply_deadzone(0.09, 0.09, 0.1)
    assert x > 0 and y > 0


def test_deadzone_rescales_so_full_deflection_is_still_full():
    x, y = apply_deadzone(1.0, 0.0, 0.3)
    assert x == pytest.approx(1.0) and y == 0.0
    x, y = apply_deadzone(0.3, 0.0, 0.3)   # exatamente na borda: sai do zero suavemente
    assert x == pytest.approx(0.0)


def test_deadzone_does_not_affect_triggers_or_buttons():
    r = convert(S(lt=0.05, buttons=["A"]), Options(deadzone=0.5))
    assert r.lt == 12 and r.buttons == ["A"]


def test_diagonal_beyond_unit_circle_is_normalised():
    x, y = apply_deadzone(1.0, 1.0, 0.0)
    assert (x * x + y * y) ** 0.5 == pytest.approx(1.0)


# ---------------- Converter + pad virtual ----------------
def make(device=None, options=None):
    dev = device or FakeDevice("Pad", 0x57E, 0x2009)
    return dev, Converter(FakeVigem, FakeSource(dev), options or Options(0.0))


def test_converter_creates_pad_only_on_start_and_removes_it_on_stop(tmp_path, monkeypatch):
    monkeypatch.setenv("SDL2XINPUT_DATA", str(tmp_path))
    dev, conv = make()
    assert conv.pad is None and conv.poll() is None
    conv.start()
    assert conv.pad is not None
    src = conv.source
    conv.stop()
    assert conv.pad is None and src.closed


def test_converter_poll_sends_report_to_pad(tmp_path, monkeypatch):
    monkeypatch.setenv("SDL2XINPUT_DATA", str(tmp_path))
    dev, conv = make()
    conv.start()
    dev.buttons.update({"A", "START"})
    dev.axes.update(lx=1.0, rt=1.0)
    r = conv.poll()
    assert r.buttons == ["A", "START"]
    assert conv.pad.buttons == (0x1000 | 0x10)
    assert (conv.pad.lx, conv.pad.rt) == (32767, 255)


def test_converter_releases_buttons_when_input_is_released(tmp_path, monkeypatch):
    monkeypatch.setenv("SDL2XINPUT_DATA", str(tmp_path))
    dev, conv = make()
    conv.start()
    dev.buttons.add("A")
    conv.poll()
    dev.buttons.clear()
    conv.poll()
    assert conv.pad.buttons == 0


def test_converter_raises_when_device_is_lost(tmp_path, monkeypatch):
    monkeypatch.setenv("SDL2XINPUT_DATA", str(tmp_path))
    dev, conv = make()
    conv.start()
    dev.plugged = False
    with pytest.raises(DeviceLost):
        conv.poll()


def test_converter_follows_option_changes_live(tmp_path, monkeypatch):
    monkeypatch.setenv("SDL2XINPUT_DATA", str(tmp_path))
    opts = Options(0.0)
    dev, conv = make(options=opts)
    conv.start()
    dev.buttons.add("A")
    assert conv.poll().buttons == ["A"]
    opts.swap_ab = True
    assert conv.poll().buttons == ["B"]


# ---------------- joystick genérico (sem mapeamento SDL) ----------------
class _Stick:
    def __init__(self, buttons=(), axes=(), hat=(0, 0)):
        self.b, self.a, self.h = list(buttons), list(axes), hat

    def get_numbuttons(self): return len(self.b)
    def get_numaxes(self): return len(self.a)
    def get_numhats(self): return 1
    def get_button(self, i): return self.b[i]
    def get_axis(self, i): return self.a[i]
    def get_hat(self, i): return self.h


class _Pygame:
    class error(Exception):
        pass

    class event:
        pump = staticmethod(lambda: None)


def joy(stick):
    src = SdlJoystickSource(stick)
    src._p = _Pygame
    return src


def test_generic_joystick_layout_buttons_hat_and_axes():
    st = _Stick(buttons=[1, 0, 0, 1, 0, 0, 0, 1, 0, 0], axes=[0.5, -0.5, 0.2, 0.0, -1.0, 1.0], hat=(1, 1))
    s = joy(st).read()
    assert s.buttons == {"A", "Y", "START", "RIGHT", "UP"}
    assert (s.lx, s.ly, s.rx, s.ry) == (0.5, -0.5, 0.2, 0.0)
    assert (s.lt, s.rt) == (0.0, 1.0)  # eixos -1..1 viram gatilhos 0..1


def test_generic_joystick_hat_down_left():
    assert joy(_Stick(buttons=[0] * 10, axes=[0] * 6, hat=(-1, -1))).read().buttons == {"LEFT", "DOWN"}


def test_generic_joystick_with_few_axes_and_buttons_does_not_crash():
    s = joy(_Stick(buttons=[1], axes=[0.1, 0.2])).read()
    assert s.buttons == {"A"} and (s.lt, s.rt, s.rx) == (0.0, 0.0, 0.0)


def test_generic_joystick_reports_loss():
    class Gone(_Stick):
        def get_numbuttons(self):
            raise _Pygame.error("joystick removed")
    with pytest.raises(DeviceLost):
        joy(Gone()).read()
