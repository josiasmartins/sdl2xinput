import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402


def pytest_collection_modifyitems(config, items):
    """Testes que abrem a janela (marcados 'gui') não rodam no CI sem tela: SDL2XINPUT_SKIP_GUI_TESTS=1."""
    if common.GUI_SKIPPED:
        skip = pytest.mark.skip(reason="SDL2XINPUT_SKIP_GUI_TESTS está definido")
        for item in items:
            if "gui" in item.keywords:
                item.add_marker(skip)


@pytest.fixture
def launch():
    """Fábrica de execuções que fecha tudo e apaga os dados temporários no fim do teste."""
    runs = []

    def _start(name, *a, **kw):
        r = common.start(name, *a, **kw)
        runs.append(r)
        return r

    def _script(name, script, **kw):
        r = _start(name, script, **kw)
        r.wait_log("script done", 45)
        return r

    def _cli(name, *args, **kw):
        r, out, code = common.run_cli(name, *args, **kw)
        runs.append(r)
        return r, out, code

    _start.script, _start.cli = _script, _cli
    yield _start
    for r in runs:
        r.stop()
        shutil.rmtree(r.data, ignore_errors=True)
