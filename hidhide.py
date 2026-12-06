"""Integração com o HidHide (https://github.com/nefarius/HidHide) para ocultar o controle original."""
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request

NOWIN = getattr(subprocess, "CREATE_NO_WINDOW", 0)
RELEASE_API = "https://api.github.com/repos/nefarius/HidHide/releases/latest"
ASSET_RE = re.compile(r"^HidHide_[\d.]+_x64\.exe$")
ASSET_PREFIX = "https://github.com/nefarius/HidHide/releases/download/"


def _registry_locations():
    """Pastas de instalação do HidHide registradas no Windows (cobre instalações fora do caminho padrão)."""
    out = []
    try:
        import winreg
        for root in (r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
                     r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"):
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root) as k:
                for n in range(winreg.QueryInfoKey(k)[0]):
                    try:
                        with winreg.OpenKey(k, winreg.EnumKey(k, n)) as s:
                            name = winreg.QueryValueEx(s, "DisplayName")[0]
                            if "hidhide" in name.lower():
                                out.append(winreg.QueryValueEx(s, "InstallLocation")[0])
                    except OSError:
                        pass
    except Exception:
        pass
    return out


def cli_path():
    dirs = []
    for env in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)"):
        r = os.environ.get(env)
        if r:
            dirs += [os.path.join(r, "Nefarius Software Solutions", "HidHide"),
                     os.path.join(r, "Nefarius Software Solutions", "HidHide", "x64")]
    dirs += _registry_locations()
    for d in dirs:
        p = os.path.join(d, "HidHideCLI.exe")
        if os.path.isfile(p):
            return p
    return None


def is_installed():
    return cli_path() is not None


def _run(*args):
    return subprocess.run([cli_path(), *args], capture_output=True, text=True,
                          creationflags=NOWIN, timeout=20)


def _ids(text):
    """Extrai (vid, pid) de um caminho de instância HID (USB ou Bluetooth)."""
    v = re.search(r"VID[_&](?:[0-9A-F]{4})?([0-9A-F]{4})", text, re.I)
    p = re.search(r"PID[_&]([0-9A-F]{4})", text, re.I)
    return (int(v.group(1), 16), int(p.group(1), 16)) if v and p else None


def _walk(o):
    if isinstance(o, str):
        yield o
    elif isinstance(o, dict):
        for v in o.values():
            yield from _walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from _walk(v)


def find_instance_paths(vid, pid):
    """Caminhos de instância HID dos dispositivos de jogo com este VID/PID."""
    r = _run("--dev-gaming")
    try:
        data = json.loads(r.stdout)
    except ValueError:
        return []
    found = []
    for s in _walk(data):
        if s.upper().startswith("HID\\") and _ids(s) == (vid, pid) and s not in found:
            found.append(s)
    return found


def hide(vid, pid, app_path):
    """Oculta o controle para todos os apps, exceto app_path. Retorna os caminhos ocultados."""
    paths = find_instance_paths(vid, pid)
    if not paths:
        return []
    _run("--app-reg", app_path)
    for p in paths:
        _run("--dev-hide", p)
    _run("--cloak-on")
    return paths


def unhide(paths):
    for p in paths:
        try:
            _run("--dev-unhide", p)
        except Exception:
            pass


last_exit_code = None
last_log = ""


def _launch(path, args, progress, wait_msg):
    """Executa path elevado (UAC) e espera terminar, mantendo a interface viva via progress()."""
    arg = ("-ArgumentList " + ",".join(f"'{a}'" for a in args)) if args else ""
    cmd = f"$p = Start-Process -LiteralPath '{path}' {arg} -Verb RunAs -Wait -PassThru; exit $p.ExitCode"
    p = subprocess.Popen(["powershell", "-NoProfile", "-Command", cmd], creationflags=NOWIN)
    while p.poll() is None:
        progress(wait_msg)
        time.sleep(0.2)
    return p.returncode


def _wait_installed(seconds, progress, msg):
    end = time.time() + seconds
    while time.time() < end:
        if is_installed():
            return True
        progress(msg)
        time.sleep(0.5)
    return is_installed()


def download_and_install(progress=lambda m: None):
    """Baixa o instalador oficial do HidHide, verifica a assinatura e instala.
    Tenta o modo silencioso; se o HidHide não aparecer, abre o instalador normal."""
    global last_exit_code, last_log
    progress("Consultando a versão mais recente do HidHide…")
    req = urllib.request.Request(RELEASE_API, headers={"User-Agent": "sdl2xinput"})
    with urllib.request.urlopen(req, timeout=20) as r:
        rel = json.load(r)
    asset = next((a for a in rel.get("assets", [])
                  if ASSET_RE.match(a["name"]) and a["browser_download_url"].startswith(ASSET_PREFIX)), None)
    if not asset:
        raise RuntimeError("Instalador do HidHide não encontrado na release.")
    dest = os.path.join(tempfile.mkdtemp(prefix="hidhide_"), asset["name"])
    progress("Baixando HidHide…")
    urllib.request.urlretrieve(asset["browser_download_url"], dest)

    sig = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         f"$s = Get-AuthenticodeSignature -LiteralPath '{dest}'; "
         "if ($s.Status -eq 'Valid' -and $s.SignerCertificate.Subject -match 'Nefarius') { 'OK' } else { 'BAD' }"],
        capture_output=True, text=True, creationflags=NOWIN)
    if sig.stdout.strip() != "OK":
        raise RuntimeError("A assinatura do instalador do HidHide não pôde ser verificada. Abortado.")

    log = os.path.join(os.path.dirname(dest), "install.log")
    # 1) silencioso (aceite o pedido de administrador do Windows)
    last_exit_code = _launch(dest, ["/exenoui", "/qn", "/norestart", "/L*v", f'"{log}"'], progress,
                             "Instalando HidHide… aceite o pedido de administrador do Windows")
    if not _wait_installed(40, progress, "Finalizando a instalação do HidHide…"):
        # 2) instalador normal, visível
        last_exit_code = _launch(dest, [], progress,
                                 "Siga o instalador do HidHide até o fim (Next → Install → Finish)")
        _wait_installed(30, progress, "Finalizando a instalação do HidHide…")
    ok = is_installed()
    if not ok and os.path.isfile(log):
        try:
            with open(log, "rb") as f:
                txt = f.read().decode("utf-16", errors="ignore") or ""
            last_log = " | ".join(l.strip() for l in txt.splitlines() if "error" in l.lower() or "return value 3" in l.lower())[-300:]
        except Exception:
            pass
    return ok
