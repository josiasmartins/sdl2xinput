# SDL2XInput

Converte controles lidos via SDL2 (DirectInput / genéricos / PS4 / PS5 / Switch Pro) em um
**Xbox 360 virtual (XInput)** no Windows, usando o driver ViGEmBus. Interface moderna em tema escuro.

## Baixar
Pegue o `SDL2XInput.exe` em [Releases](../../releases). Não precisa de Python.

- Se o **ViGEmBus** não estiver instalado, o programa oferece instalar sozinho.
- A opção **Ocultar o controle original** usa o [HidHide](https://github.com/nefarius/HidHide). Se faltar, o programa
  oferece baixar o instalador oficial (assinatura verificada) e instalar. Pode ser preciso reiniciar o Windows.
  O controle volta a aparecer ao parar a conversão.

## Rodando pelo código
```powershell
pip install -r requirements.txt
python sdl2xinput.py                         # interface gráfica
python sdl2xinput.py --cli --index 0         # terminal (menor latência)
python sdl2xinput.py --cli --hide-original --swap-ab --deadzone 0.1
```
Opções: `--index`, `--deadzone`, `--swap-ab`, `--invert-ly`, `--invert-ry`, `--hide-original`.

## Gerar os executáveis
```powershell
python make_icon.py
pyinstaller --onefile --windowed --name SDL2XInput --collect-all vgamepad --collect-all customtkinter --icon assets\icon.ico --add-data "assets;assets" sdl2xinput.py
```

## Notas
- Controles reconhecidos pelo SDL usam o mapeamento automático; os demais usam um layout genérico
  (botões 0-9, primeiro hat como D-pad, eixos 0-5).
- Usa timer de 1 ms do Windows e polling de ~1 kHz.
