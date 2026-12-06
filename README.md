# SDL2XInput

Converte controles lidos via SDL2 (DirectInput / genéricos / PS4 / PS5 / Switch Pro) em um
controle **Xbox 360 virtual (XInput)** no Windows, usando o driver ViGEmBus.

## Requisitos
- Windows 10/11
- Python 3.9+
- Driver [ViGEmBus](https://github.com/nefarius/ViGEmBus/releases) (o programa oferece instalar automaticamente se faltar)

```powershell
pip install -r requirements.txt
```

## Uso
```powershell
python sdl2xinput.py                     # interface gráfica
python sdl2xinput.py --cli --index 0     # terminal (menor latência)
python sdl2xinput.py --cli --swap-ab --deadzone 0.1 --invert-ly
```

Opções: `--index`, `--deadzone`, `--swap-ab` (layout Nintendo), `--invert-ly`, `--invert-ry`.

## Notas
- Controles reconhecidos pelo SDL usam o mapeamento automático; os demais usam um layout genérico
  (botões 0-9, primeiro hat como D-pad, eixos 0-5).
- Usa timer de 1 ms do Windows (`timeBeginPeriod`) e polling de ~1 kHz.

