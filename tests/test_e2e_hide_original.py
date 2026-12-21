"""Ocultar o controle original com HidHide (simulado) e instalar o HidHide quando faltar."""
import pytest

pytestmark = pytest.mark.gui
SWITCH = (0x057E, 0x2009)


def hides(r):
    return [(e["vid"], e["pid"]) for e in r.hidhide("hide")]


def test_hide_is_applied_on_connect_and_app_is_whitelisted(launch):
    r = launch.script("hide1", "toggle:hide,connect:PadA,wait:200")
    assert hides(r) == [SWITCH]
    assert r.hidhide("hide")[0]["app"].endswith("SDL2XInput.exe")
    assert r.state_after("connect:PadA")["hidden"] and r.config()["hide"] is True


def test_hide_off_never_calls_hidhide(launch):
    r = launch.script("hide2", "connect:PadA,wait:200,disconnect:PadA,quit")
    assert r.hidhide() == []


def test_disconnect_makes_the_original_visible_again(launch):
    r = launch.script("hide3", "toggle:hide,connect:PadA,wait:200,disconnect:PadA,wait:100")
    assert r.hidhide("unhide") and r.state_after("disconnect:PadA")["hidden"] == []


def test_closing_the_window_unhides_everything(launch):
    r = launch.script("hide4", "toggle:hide,connect:PadA,wait:200,quit")
    r.wait_exit()
    assert r.hidhide("unhide")[-1]["paths"] == r.hidhide("hide")[0]["paths"]


def test_toggling_hide_while_converting_applies_live(launch):
    r = launch.script("hide5", "connect:PadA,wait:200,toggle:hide,wait:200,toggle:hide,wait:200")
    assert hides(r) == [SWITCH]
    assert r.state_after("toggle:hide")["hidden"]
    assert r.acts()[-1][1]["hidden"] == [] and r.hidhide("unhide")


def test_hide_is_applied_per_controller(launch):
    r = launch.script("hide6", "toggle:hide,connect:PadA,connect:PadB,wait:200,disconnect:PadA,wait:200",
                      devices="PadA:057e:2009;PadB:054c:09cc")
    assert hides(r) == [SWITCH, (0x054C, 0x09CC)]
    st = r.state_after("disconnect:PadA")
    assert len(st["hidden"]) == 1 and "054C" in st["hidden"][0]


def test_controller_stays_hidden_while_unplugged_waiting_to_return(launch):
    r = launch.script("hide7", "toggle:hide,connect:PadA,wait:200,unplug:PadA,wait:1500")
    assert r.state_after("wait:1500")["hidden"] != [] and r.hidhide("unhide") == []


def test_auto_reconnect_hides_again_and_close_unhides(launch):
    r = launch.script("hide8", "toggle:hide,connect:PadA,wait:200,unplug:PadA,wait:1800,plug:PadA,wait:2500,quit")
    r.wait_exit()
    assert len(r.hidhide("hide")) == 2 and len(r.pads_created()) == 2
    assert r.hidhide("unhide")


def test_turning_auto_reconnect_off_releases_controllers_waiting_to_return(launch):
    r = launch.script("hide9", "toggle:hide,connect:PadA,wait:200,unplug:PadA,wait:1500,toggle:auto,wait:200")
    assert r.acts()[-1][1]["hidden"] == [] and r.hidhide("unhide")


def test_hidhide_not_finding_the_device_warns_but_still_converts(launch):
    r = launch.script("hide10", "hidhide:blind,toggle:hide,connect:PadA,press:PadA:A,wait:300")
    st = r.state_after("connect:PadA")
    assert st["active"] == ["PadA"] and st["hidden"] == []
    assert "Não consegui ocultar" in st["status"] and r.last_report()["buttons"] == ["A"]


# ---------------- HidHide ausente: o programa instala ----------------
def test_missing_hidhide_is_installed_by_the_app_after_asking(launch):
    r = launch.script("hhinst", "hidhide:missing,toggle:hide,connect:PadA,wait:200")
    assert r.hidhide("install"), "o programa deve baixar/instalar o HidHide sozinho"
    asks = r.dialogs("ask")
    assert "HidHide" in asks[0]["message"] and asks[0]["answer"] is True
    assert r.state_after("toggle:hide")["hide"] is True and r.config()["hide"] is True


def test_after_install_offers_windows_restart_and_does_not_reboot_for_real(launch):
    r = launch.script("hhrestart", "hidhide:missing,toggle:hide,wait:200")
    assert any("REINICIAR" in a["message"] for a in r.dialogs("ask"))
    assert r.dialogs("restart") == [{**r.dialogs("restart")[0], "delay": 30}]


def test_declining_the_restart_keeps_everything_else(launch):
    r = launch.script("hhnorestart", "hidhide:missing,toggle:hide,wait:200",
                      env={"SDL2XINPUT_FAKE_ANSWER": "yes"})
    assert len(r.dialogs("ask")) == 2


def test_declining_the_hidhide_install_turns_the_option_back_off(launch):
    r = launch.script("hhno", "hidhide:missing,toggle:hide,connect:PadA,wait:200", env={"SDL2XINPUT_FAKE_ANSWER": "no"})
    assert r.hidhide("install") == [] and r.state_after("toggle:hide")["hide"] is False
    assert r.state_after("connect:PadA")["active"] == ["PadA"]       # converte mesmo assim
    assert r.config()["hide"] is False


def test_failed_hidhide_install_is_reported_and_option_stays_off(launch):
    r = launch.script("hhfail", "hidhide:missing,hidhide:installfail,toggle:hide,wait:200")
    st = r.state_after("toggle:hide")
    assert st["hide"] is False and "não foi instalado" in st["status"] and "1603" in st["status"]
