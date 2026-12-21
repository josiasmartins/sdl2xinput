"""Driver ViGEmBus (cria o Xbox 360 virtual): carregamento do vgamepad e instalação quando faltar."""
import os
import subprocess
import sys

VIGEM_URL = "https://github.com/nefarius/ViGEmBus/releases"


def find_msi():
    """Localiza o instalador MSI do ViGEmBus que acompanha o pacote vgamepad."""
    arch = "x64" if sys.maxsize > 2**32 else "x86"
    rel = os.path.join("vgamepad", "win", "vigem", "install", arch)
    bases = [getattr(sys, "_MEIPASS", None)]
    try:
        import importlib.util
        spec = importlib.util.find_spec("vgamepad")
        if spec and spec.submodule_search_locations:
            bases.append(os.path.dirname(list(spec.submodule_search_locations)[0]))
    except Exception:
        pass
    for base in filter(None, bases):
        d = os.path.join(base, rel)
        if os.path.isdir(d):
            for f in os.listdir(d):
                if f.lower().endswith(".msi"):
                    return os.path.join(d, f)
    return None


def install_vigem():
    """Instala o ViGEmBus pedindo elevação (UAC). Retorna True se o instalador terminou bem."""
    msi = find_msi()
    if not msi:
        return False
    cmd = (f"$p = Start-Process msiexec -ArgumentList '/i','\"{msi}\"','/passive','/norestart' "
           "-Verb RunAs -Wait -PassThru; exit $p.ExitCode")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", cmd],
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:
        return False
    return r.returncode in (0, 3010)  # 3010 = instalado, precisa reiniciar


def import_vgamepad():
    import vgamepad
    return vgamepad


def load_vigem(ask, importer=import_vgamepad, installer=install_vigem):
    """Importa o vgamepad; se o driver faltar, oferece instalar o ViGEmBus.
    ask(msg) -> bool pergunta ao usuário. importer e installer podem ser trocados (testes)."""
    try:
        return importer()
    except RuntimeError as e:
        if "BUS_NOT_FOUND" not in str(e):
            raise
    if not ask("O driver ViGEmBus (necessário para criar o controle Xbox virtual) "
               "não está instalado.\nInstalar agora? (pede permissão de administrador)"):
        raise SystemExit("ViGEmBus é obrigatório. Instale manualmente em " + VIGEM_URL)
    if not installer():
        raise SystemExit("A instalação do ViGEmBus falhou ou foi cancelada.\n"
                         "Instale manualmente em " + VIGEM_URL)
    try:
        return importer()
    except RuntimeError:
        raise SystemExit("ViGEmBus instalado, mas é preciso REINICIAR o Windows. "
                         "Reinicie e abra o programa de novo.")
