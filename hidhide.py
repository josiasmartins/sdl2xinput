"""Integração com o HidHide (https://github.com/nefarius/HidHide) para ocultar o controle original."""
import ctypes
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
from ctypes import wintypes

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


class _SEI(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("fMask", ctypes.c_ulong), ("hwnd", wintypes.HWND),
                ("lpVerb", wintypes.LPCWSTR), ("lpFile", wintypes.LPCWSTR), ("lpParameters", wintypes.LPCWSTR),
                ("lpDirectory", wintypes.LPCWSTR), ("nShow", ctypes.c_int), ("hInstApp", wintypes.HINSTANCE),
                ("lpIDList", ctypes.c_void_p), ("lpClass", wintypes.LPCWSTR), ("hkeyClass", wintypes.HKEY),
                ("dwHotKey", wintypes.DWORD), ("hIconOrMonitor", wintypes.HANDLE), ("hProcess", wintypes.HANDLE)]


def _launch(path, args, progress, wait_msg):
    """Executa path como administrador (UAC) via ShellExecuteEx e espera terminar.
    Retorna (código_de_saída, erro_win32). Se o usuário recusar o UAC: (None, 1223)."""
    k32, sh32 = ctypes.windll.kernel32, ctypes.windll.shell32
    k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    sei = _SEI()
    sei.cbSize = ctypes.sizeof(sei)
    sei.fMask = 0x40  # SEE_MASK_NOCLOSEPROCESS
    sei.lpVerb, sei.lpFile, sei.lpParameters, sei.nShow = "runas", path, " ".join(args), 1
    if not sh32.ShellExecuteExW(ctypes.byref(sei)):
        return None, ctypes.GetLastError()
    h = sei.hProcess
    if not h:
        return 0, 0
    while k32.WaitForSingleObject(h, 200) == 0x102:  # WAIT_TIMEOUT
        progress(wait_msg)
    code = wintypes.DWORD()
    k32.GetExitCodeProcess(h, ctypes.byref(code))
    k32.CloseHandle(h)
    return code.value, 0


def _wait_installed(seconds, progress, msg):
    end = time.time() + seconds
    while time.time() < end:
        if is_installed():
            return True
        progress(msg)
        time.sleep(0.5)
    return is_installed()


def work_dir():
    """Pasta de trabalho com permissões normais (o mkdtemp do Python 3.12 cria pastas só para Administradores)."""
    d = os.path.join(os.environ.get("LOCALAPPDATA", tempfile.gettempdir()), "SDL2XInput", "hidhide")
    os.makedirs(d, exist_ok=True)
    return d


def _read_logs(d):
    out = []
    for f in os.listdir(d):
        if f.lower().endswith((".log", ".txt")) and f != "install-report.txt":
            p = os.path.join(d, f)
            for enc in ("utf-16", "utf-8", "cp1252"):
                try:
                    with open(p, "rb") as fh:
                        out.append(f"--- {f}\n" + fh.read().decode(enc)[-3000:])
                    break
                except Exception:
                    continue
    return "\n".join(out)


def download_and_install(progress=lambda m: None):
    """Baixa o instalador oficial do HidHide, verifica a assinatura e instala (UAC).
    Tenta /passive (instala sozinho mostrando progresso); depois modo silencioso do Advanced Installer;
    por fim o instalador normal. Grava um relatório em %LOCALAPPDATA%/SDL2XInput/hidhide."""
    global last_exit_code, last_log
    d = work_dir()
    report = []
    progress("Consultando a versão mais recente do HidHide…")
    req = urllib.request.Request(RELEASE_API, headers={"User-Agent": "sdl2xinput"})
    with urllib.request.urlopen(req, timeout=20) as r:
        rel = json.load(r)
    asset = next((a for a in rel.get("assets", [])
                  if ASSET_RE.match(a["name"]) and a["browser_download_url"].startswith(ASSET_PREFIX)), None)
    if not asset:
        raise RuntimeError("Instalador do HidHide não encontrado na release.")
    dest = os.path.join(d, asset["name"])
    progress("Baixando HidHide…")
    urllib.request.urlretrieve(asset["browser_download_url"], dest)
    report.append(f"baixado: {asset['name']} ({os.path.getsize(dest)} bytes) de {rel.get('tag_name')}")

    sig = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         f"$s = Get-AuthenticodeSignature -LiteralPath '{dest}'; "
         "if ($s.Status -eq 'Valid' -and $s.SignerCertificate.Subject -match 'Nefarius') { 'OK' } else { 'BAD' }"],
        capture_output=True, text=True, creationflags=NOWIN)
    if sig.stdout.strip() != "OK":
        raise RuntimeError("A assinatura do instalador do HidHide não pôde ser verificada. Abortado.")
    report.append("assinatura: válida (Nefarius Software Solutions)")

    log2 = os.path.join(d, "install-msi.log")
    steps = [
        (["/exenoui", "/qn", "/norestart", "/L*v", f'"{log2}"'], "Instalando HidHide… aceite o pedido de administrador do Windows"),
        ([], "Siga o instalador do HidHide até o fim (Next → Install → Finish)"),
    ]
    ok = False
    for args, msg in steps:
        last_exit_code, err = _launch(dest, args, progress, msg)
        if err == 1223:
            report.append("pedido de administrador (UAC) recusado, cancelado ou o instalador nao pode iniciar (erro 1223)")
            break
        ok = _wait_installed(20, progress, "Finalizando a instalação do HidHide…")
        report.append(f"passo {args or 'interativo'}: código {last_exit_code}, erro win32 {err}, instalado={ok}")
        if ok:
            break
    logs = _read_logs(d)
    report.append("cli: " + str(cli_path()))
    with open(os.path.join(d, "install-report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(report) + "\n\n" + logs)
    if not ok:
        last_log = report[-1][-200:] + f" · detalhes: {os.path.join(d, 'install-report.txt')}"
    return ok
