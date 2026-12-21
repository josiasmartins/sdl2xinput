"""Abrir o programa de verdade: vida, versão, arquivos criados, controles listados."""
import subprocess

import pytest

import common
from common import DEFAULT_DEVICES, TWO_DEVICES
from sdl2xinput import __version__

gui = pytest.mark.gui


def test_version_flag_prints_version():
    out = subprocess.run(common.command(cli=True) + ["--version"], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0 and __version__ in out.stdout + out.stderr


@gui
def test_starts_stays_alive_and_exits_cleanly(launch):
    r = launch("basics", "wait:300,quit")
    r.wait_log("script done")
    assert r.wait_exit() == 0
    assert f"started {__version__} backend=fake" in r.log()
    assert "event closed" in r.log()


@gui
def test_window_stays_open_without_a_script(launch):
    r = launch("idle")
    r.wait_log("started")
    assert r.alive_for(2)


@gui
def test_creates_config_file_on_close(launch):
    r = launch.script("cfgcreate", "quit")
    r.wait_exit()
    cfg = r.config()
    assert cfg["auto"] is True and cfg["hide"] is False and cfg["remembered"] == []


@gui
def test_lists_connected_controllers(launch):
    r = launch.script("list", "wait:100", devices=TWO_DEVICES)
    assert r.state_after("wait:100")["cards"] == ["PadA", "PadB"]
    assert "2 controle(s)" in r.state_after("wait:100")["status"]


@gui
def test_virtual_xbox360_is_not_listed_as_a_source(launch):
    r = launch.script("novirtual", "wait:100", devices="Xbox 360 Controller:045e:028e;PadA:057e:2009")
    assert r.state_after("wait:100")["cards"] == ["PadA"]


@gui
def test_no_controllers_shows_empty_state_and_does_not_crash(launch):
    r = launch.script("empty", "wait:100,refresh,wait:100", devices="")
    st = r.state_after("refresh")
    assert st["cards"] == [] and st["pill"].endswith("Parado")
    assert "0 controle(s)" in st["status"]
    assert r.alive()


@gui
def test_generic_joystick_without_sdl_mapping_is_listed_and_convertible(launch):
    r = launch.script("generic", "connect:PadG,press:PadG:A,wait:300", devices="PadG:1234:5678:generic")
    assert r.state_after("wait:300")["active"] == ["PadG"]
    assert r.last_report()["buttons"] == ["A"]


@gui
def test_corrupt_config_is_tolerated(launch):
    r = launch.script("corrupt", "wait:100,toggle:swap,wait:100",
                      setup=lambda d: (d / "config.json").write_text("{isto não é json", encoding="utf-8"))
    st = r.state_after("wait:100")
    assert st["auto"] is True and st["swap"] is False     # padrões
    assert r.alive()


@gui
def test_refresh_button_rescans(launch):
    r = launch.script("refresh", "wait:100,unplug:PadB,refresh,wait:100", devices=TWO_DEVICES)
    assert r.state_after("refresh")["cards"] == ["PadA"]


@gui
def test_hot_plugged_controller_appears_without_clicking_refresh(launch):
    r = launch.script("hotplug", "unplug:PadB,wait:3000,plug:PadB,wait:3000", devices=TWO_DEVICES)
    assert r.acts()[1][1]["cards"] == ["PadA"]
    assert r.acts()[-1][1]["cards"] == ["PadA", "PadB"]
