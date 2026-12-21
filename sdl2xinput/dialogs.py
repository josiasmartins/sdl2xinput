"""Caixas de diálogo reais (tkinter). Os testes usam uma versão simulada que registra e responde sozinha."""


class TkDialogs:
    def ask(self, title, message):
        from tkinter import messagebox
        return messagebox.askyesno(title, message)

    def info(self, title, message):
        from tkinter import messagebox
        messagebox.showinfo(title, message)

    def error(self, title, message):
        from tkinter import messagebox
        messagebox.showerror(title, message)
