"""Cores e recursos visuais."""
import os
import sys

BG, CARD, CARD2 = "#0e1015", "#171a21", "#20242d"
ACCENT, ACCENT_H = "#22c55e", "#16a34a"
TEXT, MUTED, DANGER, DANGER_H = "#e8eaef", "#8b93a1", "#ef4444", "#dc2626"
ACCENT_TEXT = "#04150a"

# nome neutro do botão -> texto mostrado na tela
BUTTON_LABELS = {
    "A": "A", "B": "B", "X": "X", "Y": "Y", "LB": "LB", "RB": "RB", "LS": "LS", "RS": "RS",
    "BACK": "Back", "START": "Start", "GUIDE": "Guide", "UP": "↑", "DOWN": "↓", "LEFT": "←", "RIGHT": "→",
}


def resource(rel):
    """Caminho de um arquivo empacotado (funciona no código-fonte e dentro do .exe do PyInstaller)."""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    return os.path.join(base, rel)
