"""Interface gráfica."""
import os
import tkinter as tk

from .. import __version__, debuglog
from ..backend import get_backend


def run_gui():
    be = get_backend()
    boot = tk.Tk()
    boot.withdraw()
    try:
        vg = be.load_vigem(ask=lambda m: be.dialogs.ask("SDL2XInput", m))
    except SystemExit as e:
        be.dialogs.error("SDL2XInput", str(e))
        boot.destroy()
        return
    boot.destroy()
    be.init()
    from .app import App
    app = App(be, vg)
    debuglog.log(f"started {__version__} backend={be.name}")
    script = os.environ.get("SDL2XINPUT_SCRIPT")
    if script:
        from ..testing.script import ScriptRunner
        ScriptRunner(app, be, script).start()
    app.mainloop()
