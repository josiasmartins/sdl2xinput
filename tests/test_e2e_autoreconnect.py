"""Reconexão automática de controles já usados."""
import pytest

from common import TWO_DEVICES

pytestmark = pytest.mark.gui
UNPLUG_REPLUG = "unplug:PadA,wait:1800,plug:PadA,wait:2500"


def connects(r, name="PadA"):
    return [e for e in r.events("connect") if name in e]


def test_replugged_known_controller_reconnects_by_itself(launch):
    r = launch.script("auto1", f"connect:PadA,wait:200,{UNPLUG_REPLUG}")
    assert len(connects(r)) == 2 and "auto-connect PadA" in r.events()
    assert r.state_after("wait:2500")["active"] == ["PadA"]
    assert len(r.pads()) == 1 and len(r.pads_created()) == 2


def test_reconnected_controller_converts_again(launch):
    r = launch.script("auto2", f"connect:PadA,{UNPLUG_REPLUG},press:PadA:B,wait:300")
    assert r.last_report()["buttons"] == ["B"]


def test_controller_never_used_is_not_auto_connected(launch):
    r = launch.script("auto3", "wait:200,unplug:PadA,wait:1800,plug:PadA,wait:2500")
    assert connects(r) == [] and r.pads_created() == []


def test_manual_disconnect_does_not_reconnect_by_itself(launch):
    r = launch.script("auto4", "connect:PadA,wait:200,disconnect:PadA,wait:2500")
    assert len(connects(r)) == 1 and r.pads() == set()
    assert r.state_after("wait:2500")["paused"] == ["PadA"]


def test_manually_disconnected_controller_reconnects_after_being_replugged(launch):
    r = launch.script("auto5", f"connect:PadA,disconnect:PadA,wait:300,{UNPLUG_REPLUG}")
    assert len(connects(r)) == 2


def test_auto_reconnect_can_be_turned_off(launch):
    r = launch.script("auto6", f"toggle:auto,connect:PadA,wait:200,{UNPLUG_REPLUG}")
    assert len(connects(r)) == 1 and r.pads() == set()


def test_known_controller_connects_at_startup_in_a_new_run(launch):
    r1 = launch.script("auto7", "connect:PadA,quit")
    r1.wait_exit()
    r2 = launch("auto7", "wait:2500,quit", data=r1.data)
    r2.wait_log("script done")
    assert "auto-connect PadA" in r2.events() and len(r2.pads_created()) == 1


def test_only_remembered_controllers_come_back(launch):
    r = launch.script("auto8", "connect:PadA,wait:200,unplug:PadA,unplug:PadB,wait:1800,plug:PadA,plug:PadB,wait:2500",
                      devices=TWO_DEVICES)
    assert len(connects(r, "PadA")) == 2 and connects(r, "PadB") == []


def test_unplugging_one_of_two_keeps_the_other_converting(launch):
    r = launch.script("auto9", "connect:PadA,connect:PadB,wait:200,unplug:PadA,wait:1800,press:PadB:X,wait:300",
                      devices=TWO_DEVICES)
    assert r.state_after("wait:300")["active"] == ["PadB"]
    assert r.last_report(r.pads_created()[1])["buttons"] == ["X"]
