"""Apoio dos testes de ponta a ponta: abre o SDL2XInput de verdade com dados isolados e controles simulados.

Como no Aurora: cada teste inicia o programa real (ou o .exe, se SDL2XINPUT_EXE estiver definido), controla
pelo roteiro (SDL2XINPUT_SCRIPT) e confere o que o programa registra (debug.log), grava (config.json) ou faz
(o que o Xbox 360 virtual recebeu, o que o HidHide foi mandado fazer, as perguntas ao usuário).
"""
import json
import locale
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUI_SKIPPED = bool(os.environ.get("SDL2XINPUT_SKIP_GUI_TESTS"))
# Em máquinas lentas ou ocupadas, o import do pygame e do Tk pode levar dezenas de segundos.
SLOW = float(os.environ.get("SDL2XINPUT_TEST_SLOW", "1"))

DEFAULT_DEVICES = "PadA:057e:2009"
TWO_DEVICES = "PadA:057e:2009;PadB:054c:09cc"


def command(cli=False):
    """cli=True usa o SDL2XINPUT_CLI_EXE (o exe de console); o exe da janela não tem saída padrão."""
    exe = os.environ.get("SDL2XINPUT_CLI_EXE" if cli else "SDL2XINPUT_EXE")
    return [exe] if exe else [sys.executable, str(ROOT / "launcher.py")]


class Run:
    def __init__(self, name, proc, data):
        self.name, self.proc, self.data = name, proc, data

    # ---- o que o programa deixou para trás ----
    def read(self, filename):
        try:
            return (self.data / filename).read_text(encoding="utf-8")
        except OSError:
            return ""

    def log(self):
        return self.read("debug.log")

    def jsonl(self, filename):
        return [json.loads(line) for line in self.read(filename).splitlines() if line.strip()]

    def config(self):
        try:
            return json.loads(self.read("config.json"))
        except ValueError:
            return {}

    def events(self, prefix=None):
        """Linhas 'event ...' do log (conectou, perdeu, reconectou, ...)."""
        lines = [l[len("event "):] for l in self.log().splitlines() if l.startswith("event ")]
        return [l for l in lines if prefix is None or l.startswith(prefix)]

    def acts(self):
        """Passos do roteiro: lista de (passo, estado)."""
        out = []
        for l in self.log().splitlines():
            if l.startswith("act ") and " -> " in l:
                step, state = l[4:].split(" -> ", 1)
                out.append((step, json.loads(state)))
        return out

    def state_after(self, step):
        return next(s for st, s in self.acts() if st == step)

    # ---- o Xbox 360 virtual ----
    def pads(self):
        """Ids dos Xbox 360 virtuais atualmente conectados."""
        alive = set()
        for e in self.jsonl("virtual.jsonl"):
            if e["ev"] == "connected":
                alive.add(e["pad"])
            elif e["ev"] == "disconnected":
                alive.discard(e["pad"])
        return alive

    def pads_created(self):
        return [e["pad"] for e in self.jsonl("virtual.jsonl") if e["ev"] == "connected"]

    def reports(self, pad=None):
        return [e for e in self.jsonl("virtual.jsonl") if e["ev"] == "report" and pad in (None, e["pad"])]

    def before_stop(self, pad=None):
        """Último relatório antes do reset final que o pad recebe ao parar (CLI encerra com tudo neutro)."""
        return self.reports(pad)[-2]

    def last_report(self, pad=None):
        r = self.reports(pad)
        return r[-1] if r else None

    def hidhide(self, op=None):
        return [e for e in self.jsonl("hidhide.jsonl") if op in (None, e["op"])]

    def dialogs(self, kind=None):
        return [e for e in self.jsonl("dialogs.jsonl") if kind in (None, e["kind"])]

    # ---- esperas ----
    def alive(self):
        return self.proc.poll() is None

    def wait_until(self, what, fn, secs=20):
        secs *= 3 * SLOW
        end = time.time() + secs
        while time.time() < end:
            if fn():
                return
            time.sleep(0.05)
        raise AssertionError(f"{what}: não aconteceu em {secs} s\n--- debug.log\n{self.log()}\n"
                             f"--- virtual.jsonl\n{self.read('virtual.jsonl')[-800:]}")

    def wait_log(self, needle, secs=30):
        def seen():
            assert self.alive() or needle in self.log(), f"o programa fechou antes de '{needle}':\n{self.log()}"
            return needle in self.log()
        self.wait_until(f"'{needle}' no log", seen, secs)
        return self.log()

    def wait_exit(self, secs=30):
        self.wait_until("o programa fechar", lambda: not self.alive(), secs)
        return self.proc.returncode

    def alive_for(self, secs):
        end = time.time() + secs
        while time.time() < end:
            if not self.alive():
                return False
            time.sleep(0.1)
        return True

    def stop(self):
        if self.alive():
            subprocess.run(["taskkill", "/PID", str(self.proc.pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
        for stream in (self.proc.stdout, self.proc.stderr, self.proc.stdin):
            if stream:
                stream.close()


def fresh_dir(name):
    d = Path(tempfile.gettempdir()) / f"sdl2xinput-e2e-{os.getpid()}-{name}"
    if d.exists():
        import shutil
        shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    return d


def start(name, script="", devices=DEFAULT_DEVICES, args=(), env=None, setup=None, stdin=None, data=None):
    """Abre o programa com controles simulados e dados isolados. `setup(data_dir)` prepara arquivos antes."""
    if data is None:
        data = fresh_dir(name)
    else:  # reaproveita só o config; logs de uma execução anterior atrapalhariam as esperas
        for old in list(data.glob("*.log")) + list(data.glob("*.jsonl")):
            old.unlink()
    if setup:
        setup(data)
    e = dict(os.environ)
    e.update(SDL2XINPUT_FAKE="1", SDL2XINPUT_DATA=str(data), SDL2XINPUT_FAKE_DEVICES=devices, SDL2XINPUT_LOG="1")
    e.pop("SDL2XINPUT_SCRIPT", None)
    if script:
        e["SDL2XINPUT_SCRIPT"] = script
    e.update(env or {})
    proc = subprocess.Popen(command(cli="--cli" in args) + list(args), env=e, cwd=ROOT, stdin=subprocess.PIPE if stdin is not None else subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding=locale.getpreferredencoding(False), errors="replace")  # a saída do programa usa a codificação do console
    if stdin is not None:
        proc.stdin.write(stdin)
        proc.stdin.close()
    return Run(name, proc, data)


def run_script(name, script, **kw):
    """Abre a interface, roda o roteiro até o fim e devolve a execução (ainda aberta)."""
    r = start(name, script, **kw)
    r.wait_log("script done", 45)
    return r


def run_cli(name, *args, secs=20, **kw):
    """Roda o modo terminal até acabar e devolve (execução, saída padrão, código de saída)."""
    r = start(name, "", args=("--cli", *args), **kw)
    code = r.wait_exit(secs)
    out = r.proc.stdout.read()
    err = r.proc.stderr.read()
    return r, out + err, code
