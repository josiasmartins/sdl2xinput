"""O que o Xbox 360 virtual recebe para cada coisa que o controle faz."""
import pytest

from common import TWO_DEVICES

pytestmark = pytest.mark.gui

NEUTRAL = dict(buttons=[], lx=0, ly=0, rx=0, ry=0, lt=0, rt=0)


def final(r, **over):
    return {**NEUTRAL, **over}


def got(r, pad=None):
    rep = dict(r.last_report(pad))
    rep.pop("t"), rep.pop("ev"), rep.pop("pad")
    return rep


def test_connect_creates_exactly_one_virtual_xbox_pad(launch):
    r = launch.script("one", "connect:PadA,wait:200")
    assert len(r.pads_created()) == 1 and len(r.pads()) == 1
    assert got(r) == NEUTRAL


def test_buttons_and_dpad_reach_the_virtual_pad(launch):
    r = launch.script("buttons", "connect:PadA,press:PadA:A,press:PadA:UP,press:PadA:LB,press:PadA:START,wait:300")
    assert got(r)["buttons"] == ["A", "LB", "START", "UP"]


def test_releasing_buttons_clears_them(launch):
    r = launch.script("release", "connect:PadA,press:PadA:X,wait:200,release:PadA:X,wait:300")
    assert got(r)["buttons"] == []
    assert any(e["buttons"] == ["X"] for e in r.reports())


def test_sticks_with_y_flip(launch):
    r = launch.script("sticks", "deadzone:0,connect:PadA,stick:PadA:left:1:0,stick:PadA:right:0:1,wait:300")
    rep = got(r)
    assert (rep["lx"], rep["ly"]) == (32767, 0)          # direita
    assert (rep["rx"], rep["ry"]) == (0, -32767)         # SDL: Y positivo = baixo -> XInput negativo


def test_triggers(launch):
    r = launch.script("triggers", "connect:PadA,trigger:PadA:left:1,trigger:PadA:right:0.5,wait:300")
    rep = got(r)
    assert (rep["lt"], rep["rt"]) == (255, 127)


def test_deadzone_option_filters_small_stick_noise(launch):
    r = launch.script("dz", "deadzone:0.3,connect:PadA,stick:PadA:left:0.2:0,wait:300")
    assert got(r)["lx"] == 0
    r2 = launch.script("dz2", "deadzone:0.0,connect:PadA,stick:PadA:left:0.2:0,wait:300")
    assert got(r2)["lx"] == pytest.approx(0.2 * 32767, abs=2)


def test_zero_deadzone_with_idle_sticks_does_not_break_conversion(launch):
    r = launch.script("dz0", "deadzone:0,connect:PadA,press:PadA:A,wait:300")
    assert got(r)["buttons"] == ["A"] and r.alive()


def test_swap_ab_xy_applies_live(launch):
    r = launch.script("swap", "connect:PadA,press:PadA:A,press:PadA:Y,wait:250,toggle:swap,wait:300")
    assert got(r)["buttons"] == ["B", "X"]
    assert any(e["buttons"] == ["A", "Y"] for e in r.reports())      # antes de trocar


def test_invert_left_and_right_y_are_independent(launch):
    r = launch.script("inv", "connect:PadA,stick:PadA:left:0:-1,stick:PadA:right:0:-1,wait:250,"
                             "toggle:ily,wait:250,toggle:iry,wait:250")
    reps = [(e["ly"], e["ry"]) for e in r.reports()]
    assert reps[-1] == (-32767, -32767)
    assert (-32767, 32767) in reps and (32767, 32767) in reps


def test_two_controllers_convert_independently(launch):
    r = launch.script("two", "connect:PadA,connect:PadB,press:PadA:A,press:PadB:B,trigger:PadB:left:1,wait:300",
                      devices=TWO_DEVICES)
    a, b = r.pads_created()
    assert len(r.pads()) == 2 and a != b
    assert got(r, a)["buttons"] == ["A"] and got(r, a)["lt"] == 0
    assert got(r, b)["buttons"] == ["B"] and got(r, b)["lt"] == 255


def test_each_controller_has_its_own_connect_button(launch):
    r = launch.script("indiv", "connect:PadB,wait:200", devices=TWO_DEVICES)
    assert r.state_after("connect:PadB")["active"] == ["PadB"]
    assert len(r.pads()) == 1


def test_disconnect_removes_only_that_virtual_pad(launch):
    r = launch.script("disc", "connect:PadA,connect:PadB,wait:200,disconnect:PadA,wait:200", devices=TWO_DEVICES)
    st = r.state_after("disconnect:PadA")
    assert st["active"] == ["PadB"] and len(r.pads()) == 1
    assert st["pill"].endswith("1 ativo(s)")


def test_pill_reflects_active_count(launch):
    r = launch.script("pill", "wait:100,connect:PadA,connect:PadB,disconnect:PadA,disconnect:PadB",
                      devices=TWO_DEVICES)
    pills = [s["pill"] for _, s in r.acts()]
    assert pills[0].endswith("Parado") and pills[2].endswith("2 ativo(s)") and pills[-1].endswith("Parado")


def test_unplugging_a_converting_controller_stops_its_pad(launch):
    r = launch.script("lost", "connect:PadA,wait:200,unplug:PadA,wait:700")
    assert r.pads() == set() and "lost PadA" in r.events()
    assert r.state_after("wait:700")["active"] == []
