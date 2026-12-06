"""Gera assets/icon.ico e assets/icon.png (requer Pillow)."""
import os
from PIL import Image, ImageDraw, ImageFilter

S = 1024
os.makedirs("assets", exist_ok=True)

# fundo: quadrado arredondado com gradiente diagonal escuro -> verde
bg = Image.new("RGBA", (S, S))
px = bg.load()
c1, c2 = (14, 17, 24), (16, 78, 56)
for y in range(S):
    for x in range(S):
        t = (x + y) / (2 * S - 2)
        px[x, y] = tuple(int(a + (b - a) * t) for a, b in zip(c1, c2)) + (255,)
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle((0, 0, S - 1, S - 1), radius=230, fill=255)
bg.putalpha(mask)

# brilho verde atrás do controle
glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
ImageDraw.Draw(glow).ellipse((200, 330, 824, 760), fill=(34, 197, 94, 150))
glow = glow.filter(ImageFilter.GaussianBlur(70))
bg = Image.alpha_composite(bg, glow)

# controle (silhueta branca)
pad = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(pad)
W = (240, 244, 248, 255)
d.rounded_rectangle((190, 380, 834, 650), radius=135, fill=W)       # corpo
d.ellipse((165, 470, 395, 790), fill=W)                              # empunhadura esq
d.ellipse((629, 470, 859, 790), fill=W)                              # empunhadura dir
d.rectangle((300, 420, 724, 480), fill=W)
bg = Image.alpha_composite(bg, pad)

# detalhes (cor de fundo escura / verde)
d = ImageDraw.Draw(bg)
dark = (18, 24, 32, 255)
green = (34, 197, 94, 255)
# direcional
d.rounded_rectangle((300, 475, 380, 625), radius=18, fill=dark)
d.rounded_rectangle((260, 515, 420, 585), radius=18, fill=dark)
# botões
for (cx, cy, col) in ((715, 470, green), (775, 530, dark), (655, 530, dark), (715, 590, dark)):
    d.ellipse((cx - 36, cy - 36, cx + 36, cy + 36), fill=col)
# analógicos
d.ellipse((430, 560, 520, 650), fill=dark)
d.ellipse((545, 560, 635, 650), fill=dark)
# gatilhos
d.rounded_rectangle((250, 330, 410, 385), radius=26, fill=W)
d.rounded_rectangle((614, 330, 774, 385), radius=26, fill=W)

bg.save("assets/icon.png")
bg.save("assets/icon.ico", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
print("ok")
