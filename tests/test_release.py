"""Consistência da release: versão, README em inglês e arquivos de build."""
import re
from pathlib import Path

from sdl2xinput import __version__

ROOT = Path(__file__).resolve().parents[1]


def test_version_resource_matches_package_version():
    text = (ROOT / "version_info.txt").read_text(encoding="utf-8")
    nums = tuple(int(x) for x in __version__.split("."))
    assert f"filevers={nums + (0,)}" in text and f"prodvers={nums + (0,)}" in text
    assert f"StringStruct('FileVersion', '{__version__}')" in text
    assert f"StringStruct('ProductVersion', '{__version__}')" in text


def test_readme_is_english_and_documents_the_features():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for word in (" não ", " você ", " para o ", " controle ", " ocultar "):
        assert word not in readme.lower(), f"README parece ter português: {word!r}"
    for section in ("Features", "Install", "Usage", "Auto-reconnect", "Hide the original", "Tests", "Build"):
        assert re.search(rf"^#+ .*{section}", readme, re.I | re.M), f"README sem seção '{section}'"


def test_icon_and_entrypoint_exist():
    for f in ("assets/icon.ico", "assets/icon.png", "launcher.py", "requirements.txt", "pytest.ini"):
        assert (ROOT / f).exists(), f


def test_ci_workflow_skips_gui_tests():
    wf = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
    assert "SDL2XINPUT_SKIP_GUI_TESTS" in wf and "pytest" in wf
