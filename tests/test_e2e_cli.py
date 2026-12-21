"""Modo terminal (--cli), sem janela: roda mesmo no CI."""
import pytest

from common import TWO_DEVICES, DEFAULT_DEVICES

SWITCH = (0x057E, 0x2009)


def test_cli_converts_first_controller_by_default(launch):
    r, out, code = launch.cli("cli1", "--duration", "1", env={"SDL2XINPUT_FAKE_INPUT": "PadA=A+LB,ly=-1,lt=1"})
    assert code == 0 and "0: PadA" in out and "Convertendo 'PadA'" in out
    rep = r.before_stop()
    assert rep["buttons"] == ["A", "LB"] and rep["ly"] == 32767 and rep["lt"] == 255
    assert r.pads() == set()      # o pad some ao encerrar


def test_cli_index_selects_a_specific_controller(launch):
    r, out, code = launch.cli("cli2", "--index", "1", "--duration", "1", devices=TWO_DEVICES)
    assert code == 0 and "Convertendo 'PadB'" in out and "PadA'" not in out.split("Ctrl+C")[0].split("Convertendo")[-1]
    assert len(r.pads_created()) == 1


def test_cli_several_indexes(launch):
    r, out, code = launch.cli("cli3", "--index", "0", "1", "--duration", "1", devices=TWO_DEVICES)
    assert len(r.pads_created()) == 2


def test_cli_all(launch):
    r, out, code = launch.cli("cli4", "--all", "--duration", "1", devices=TWO_DEVICES,
                              env={"SDL2XINPUT_FAKE_INPUT": "PadA=A;PadB=B"})
    a, b = r.pads_created()
    assert r.before_stop(a)["buttons"] == ["A"] and r.before_stop(b)["buttons"] == ["B"]


def test_cli_invalid_index_fails_with_message(launch):
    r, out, code = launch.cli("cli5", "--index", "7", "--duration", "1")
    assert code != 0 and "Índice 7 inválido" in out and r.pads_created() == []


def test_cli_without_controllers_fails_with_message(launch):
    r, out, code = launch.cli("cli6", "--duration", "1", devices="")
    assert code != 0 and "Nenhum controle" in out


def test_cli_options_swap_invert_deadzone(launch):
    r, out, code = launch.cli("cli7", "--swap-ab", "--invert-ly", "--invert-ry", "--deadzone", "0.5", "--duration", "1",
                              env={"SDL2XINPUT_FAKE_INPUT": "PadA=A+X,ly=-1,ry=-1"})
    rep = r.before_stop()
    assert rep["buttons"] == ["B", "Y"] and rep["ly"] == -32767 and rep["ry"] == -32767


def test_cli_hide_original_hides_and_restores_on_exit(launch):
    r, out, code = launch.cli("cli8", "--hide-original", "--duration", "1")
    assert code == 0 and "oculto" in out
    assert [(e["vid"], e["pid"]) for e in r.hidhide("hide")] == [SWITCH]
    assert r.hidhide("unhide")[-1]["paths"] == r.hidhide("hide")[0]["paths"]


def test_cli_hide_original_without_hidhide_fails(launch):
    r, out, code = launch.cli("cli9", "--hide-original", "--duration", "1", env={"SDL2XINPUT_FAKE_HIDHIDE": "missing"})
    assert code != 0 and "HidHide não instalado" in out and r.pads_created() == []


def test_cli_ignores_the_virtual_xbox(launch):
    r, out, code = launch.cli("cli10", "--all", "--duration", "1", devices="Xbox 360 Controller:045e:028e;PadA:057e:2009")
    assert "Xbox 360 Controller" not in out and len(r.pads_created()) == 1


# ---------------- ViGEmBus ausente ----------------
def test_cli_installs_vigem_when_missing_after_asking(launch):
    r, out, code = launch.cli("cli11", "--duration", "1", env={"SDL2XINPUT_FAKE_VIGEM": "missing"}, stdin="s\n")
    assert code == 0 and r.jsonl("vigem.jsonl")[0]["op"] == "install" and len(r.pads_created()) == 1


def test_cli_declining_vigem_install_exits(launch):
    r, out, code = launch.cli("cli12", "--duration", "1", env={"SDL2XINPUT_FAKE_VIGEM": "missing"}, stdin="n\n")
    assert code != 0 and "obrigatório" in out and r.jsonl("vigem.jsonl") == []


def test_cli_failed_vigem_install_exits(launch):
    r, out, code = launch.cli("cli13", "--duration", "1", env={"SDL2XINPUT_FAKE_VIGEM": "installfail"}, stdin="s\n")
    assert code != 0 and "falhou" in out
