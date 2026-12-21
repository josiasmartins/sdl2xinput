"""Configuração, identificação de controles, HidHide (análise do JSON) e instalação do ViGEmBus."""
import json

import pytest

from sdl2xinput import config, hidhide, vigem
from sdl2xinput.devices import Device, device_keys, without_virtual_pad


# ---------------- config ----------------
def test_config_roundtrip_in_isolated_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("SDL2XINPUT_DATA", str(tmp_path / "novo"))
    assert config.load_config() == {}
    config.save_config({"swap": True, "deadzone": 0.2})
    assert config.load_config() == {"swap": True, "deadzone": 0.2}
    assert (tmp_path / "novo" / "config.json").exists()


@pytest.mark.parametrize("content", ["{nao é json", "", "[1, 2]", "42"])
def test_corrupt_or_wrong_shaped_config_is_ignored(tmp_path, monkeypatch, content):
    monkeypatch.setenv("SDL2XINPUT_DATA", str(tmp_path))
    (tmp_path / "config.json").write_text(content, encoding="utf-8")
    assert config.load_config() == {}


def test_default_data_dir_is_under_localappdata(monkeypatch, tmp_path):
    monkeypatch.delenv("SDL2XINPUT_DATA", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert config.data_dir() == str(tmp_path / "SDL2XInput")


# ---------------- dispositivos ----------------
def D(i, name, vid=0x57E, pid=0x2009, mapped=True):
    return Device(i, name, vid, pid, mapped)


def test_virtual_xbox360_is_never_listed_as_input():
    devs = [D(0, "Xbox 360 Controller", 0x045E, 0x028E), D(1, "Pro Controller")]
    assert [d.name for d in without_virtual_pad(devs)] == ["Pro Controller"]


def test_real_xbox_controllers_with_other_pid_are_kept():
    assert len(without_virtual_pad([D(0, "Xbox One", 0x045E, 0x02FF)])) == 1


def test_device_keys_are_stable_when_indexes_change():
    a = dict(device_keys([D(0, "Pad A"), D(1, "Pad B", 0x54C, 0x9CC)]))
    b = dict(device_keys([D(5, "Pad B", 0x54C, 0x9CC), D(6, "Pad A")]))   # outra ordem e outros índices
    assert set(a) == set(b)


def test_two_identical_controllers_get_distinct_keys():
    keys = [k for k, _ in device_keys([D(0, "Pro Controller"), D(1, "Pro Controller")])]
    assert len(set(keys)) == 2 and keys[0][:3] == keys[1][:3]


def test_device_kind_and_label():
    assert D(0, "X").kind == "mapeado" and D(0, "X", mapped=False).kind == "genérico"
    assert D(3, "Pad").label.startswith("3: Pad")


# ---------------- HidHide ----------------
SWITCH = r"HID\{00001124-0000-1000-8000-00805f9b34fb}_VID&0002057e_PID&2009\8&1dfecf56&3&0000"
XBOX = r"HID\VID_045E&PID_028E&IG_01\7&1a2b3c4d&0&0000"
DUALSENSE = r"HID\VID_054C&PID_0CE6\7&aaaa&0&0000"


@pytest.mark.parametrize("path,ids", [
    (SWITCH, (0x057E, 0x2009)),          # Bluetooth: VID&0002057e
    (XBOX, (0x045E, 0x028E)),            # USB
    (DUALSENSE, (0x054C, 0x0CE6)),
    (r"HID\VID_054c&pid_0ce6\x", (0x054C, 0x0CE6)),   # minúsculas
])
def test_hidhide_parses_usb_and_bluetooth_ids(path, ids):
    assert hidhide._ids(path) == ids


def test_hidhide_ids_returns_none_for_unrelated_text():
    assert hidhide._ids(r"HID\SOMETHING\123") is None


class Done:
    def __init__(self, out=""):
        self.stdout, self.returncode = out, 0


def gaming_json():
    return json.dumps([{"friendlyName": "Pro Controller", "devices": [
        {"deviceInstancePath": SWITCH, "present": True},
        {"deviceInstancePath": XBOX, "present": True},
        {"deviceInstancePath": SWITCH, "present": True},       # duplicado
        {"deviceInstancePath": r"USB\VID_057E&PID_2009\1"}]}])


@pytest.fixture
def hh(monkeypatch):
    calls = []

    def fake_run(*args):
        calls.append(args)
        return Done(gaming_json() if args == ("--dev-gaming",) else "")
    monkeypatch.setattr(hidhide, "_run", fake_run)
    return calls


def test_find_instance_paths_matches_only_this_vid_pid_without_duplicates(hh):
    assert hidhide.find_instance_paths(0x057E, 0x2009) == [SWITCH]
    assert hidhide.find_instance_paths(0x045E, 0x028E) == [XBOX]
    assert hidhide.find_instance_paths(0x1111, 0x2222) == []


def test_find_instance_paths_survives_garbage_output(monkeypatch):
    monkeypatch.setattr(hidhide, "_run", lambda *a: Done("isso não é json"))
    assert hidhide.find_instance_paths(0x057E, 0x2009) == []


def test_hide_whitelists_app_hides_device_and_turns_cloak_on(hh):
    paths = hidhide.hide(0x057E, 0x2009, r"C:\app\SDL2XInput.exe")
    assert paths == [SWITCH]
    assert ("--app-reg", r"C:\app\SDL2XInput.exe") in hh
    assert ("--dev-hide", SWITCH) in hh
    assert ("--cloak-on",) in hh
    assert hh.index(("--app-reg", r"C:\app\SDL2XInput.exe")) < hh.index(("--dev-hide", SWITCH))


def test_hide_does_nothing_when_device_is_not_found(hh):
    assert hidhide.hide(0x1111, 0x2222, "x.exe") == []
    assert ("--cloak-on",) not in hh


def test_unhide_restores_each_path_and_ignores_errors(monkeypatch):
    seen = []

    def fake_run(*args):
        seen.append(args)
        if args[1] == "a":
            raise RuntimeError("falhou")
        return Done()
    monkeypatch.setattr(hidhide, "_run", fake_run)
    hidhide.unhide(["a", "b"])
    assert seen == [("--dev-unhide", "a"), ("--dev-unhide", "b")]


def test_is_installed_follows_cli_presence(monkeypatch):
    monkeypatch.setattr(hidhide, "cli_path", lambda: None)
    assert not hidhide.is_installed()
    monkeypatch.setattr(hidhide, "cli_path", lambda: r"C:\x\HidHideCLI.exe")
    assert hidhide.is_installed()


def test_work_dir_lives_in_data_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("SDL2XINPUT_DATA", str(tmp_path))
    assert hidhide.work_dir().startswith(str(tmp_path))


# ---------------- ViGEmBus ----------------
BUS_MISSING = RuntimeError("VIGEM_ERROR_BUS_NOT_FOUND")


def test_vigem_ok_never_asks():
    ask = lambda m: pytest.fail("não devia perguntar")
    assert vigem.load_vigem(ask, importer=lambda: "vg") == "vg"


def test_vigem_missing_asks_installs_and_retries():
    state = {"installed": False, "asked": 0}

    def importer():
        if not state["installed"]:
            raise BUS_MISSING
        return "vg"

    def installer():
        state["installed"] = True
        return True

    def ask(m):
        state["asked"] += 1
        return True
    assert vigem.load_vigem(ask, importer, installer) == "vg"
    assert state["asked"] == 1


def test_vigem_user_declines_install():
    def installer():
        pytest.fail("não devia instalar")
    with pytest.raises(SystemExit, match="obrigatório"):
        vigem.load_vigem(lambda m: False, lambda: (_ for _ in ()).throw(BUS_MISSING), installer)


def test_vigem_install_failure_is_reported():
    with pytest.raises(SystemExit, match="falhou"):
        vigem.load_vigem(lambda m: True, lambda: (_ for _ in ()).throw(BUS_MISSING), lambda: False)


def test_vigem_installed_but_needs_reboot():
    with pytest.raises(SystemExit, match="REINICIAR"):
        vigem.load_vigem(lambda m: True, lambda: (_ for _ in ()).throw(BUS_MISSING), lambda: True)


def test_vigem_other_errors_are_not_swallowed():
    with pytest.raises(RuntimeError, match="outro"):
        vigem.load_vigem(lambda m: True, lambda: (_ for _ in ()).throw(RuntimeError("outro erro")))


def test_bundled_vigem_installer_is_found():
    msi = vigem.find_msi()
    assert msi and msi.lower().endswith(".msi")
