"""ViGEmBus ausente na interface gráfica."""
import pytest

pytestmark = pytest.mark.gui


def test_gui_offers_to_install_vigem_and_then_starts(launch):
    r = launch.script("vg1", "connect:PadA,wait:200", env={"SDL2XINPUT_FAKE_VIGEM": "missing"})
    assert "ViGEmBus" in r.dialogs("ask")[0]["message"]
    assert r.jsonl("vigem.jsonl")[0]["op"] == "install" and len(r.pads_created()) == 1


def test_gui_declining_vigem_shows_error_and_exits(launch):
    r = launch("vg2", "wait:100", env={"SDL2XINPUT_FAKE_VIGEM": "missing", "SDL2XINPUT_FAKE_ANSWER": "no"})
    assert r.wait_exit() == 0
    assert r.dialogs("error") and "obrigatório" in r.dialogs("error")[0]["message"]
    assert "started" not in r.log()


def test_gui_failed_vigem_install_shows_error_and_exits(launch):
    r = launch("vg3", "wait:100", env={"SDL2XINPUT_FAKE_VIGEM": "installfail"})
    assert r.wait_exit() == 0
    assert "falhou" in r.dialogs("error")[0]["message"] and "started" not in r.log()
