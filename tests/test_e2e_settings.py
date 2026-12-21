"""Opções salvas e restauradas entre execuções."""
import pytest

pytestmark = pytest.mark.gui


def test_options_are_saved_on_close(launch):
    r = launch.script("save", "toggle:swap,toggle:ily,toggle:iry,toggle:auto,deadzone:0.25,quit")
    r.wait_exit()
    cfg = r.config()
    assert cfg["swap"] and cfg["invert_ly"] and cfg["invert_ry"]
    assert cfg["auto"] is False and cfg["deadzone"] == 0.25


def test_options_are_restored_on_next_start(launch):
    r1 = launch.script("restore", "toggle:swap,toggle:iry,toggle:auto,deadzone:0.3,quit")
    r1.wait_exit()
    r2 = launch("restore", "wait:150,quit", data=r1.data)
    r2.wait_log("script done")
    st = r2.state_after("wait:150")
    assert (st["swap"], st["invert_ly"], st["invert_ry"], st["auto"], st["deadzone"]) == (True, False, True, False, 0.3)


def test_restored_swap_option_affects_the_virtual_pad(launch):
    r1 = launch.script("swapkeep", "toggle:swap,quit")
    r1.wait_exit()
    r2 = launch("swapkeep", "connect:PadA,press:PadA:A,wait:300", data=r1.data)
    r2.wait_log("script done")
    assert r2.last_report()["buttons"] == ["B"]


def test_connecting_remembers_the_controller(launch):
    r = launch.script("remember", "connect:PadA,quit")
    r.wait_exit()
    assert r.config()["remembered"] == [[0x057E, 0x2009, "PadA", 0]]


def test_options_are_saved_as_soon_as_they_change(launch):
    r = launch.script("immediate", "toggle:auto,wait:200")      # sem fechar a janela
    assert r.config()["auto"] is False
