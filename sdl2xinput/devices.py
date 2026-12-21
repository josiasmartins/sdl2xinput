"""Modelo de dispositivo de entrada, independente de onde ele vem (SDL de verdade ou simulado nos testes)."""
from dataclasses import dataclass

# O Xbox 360 virtual que nós mesmos criamos: não pode aparecer como entrada (viraria um loop).
VIRTUAL_XBOX360 = (0x045E, 0x028E)


@dataclass(frozen=True)
class Device:
    index: int            # posição atual na lista do SDL (muda ao plugar/desplugar)
    name: str
    vid: int | None
    pid: int | None
    mapped: bool          # True: o SDL conhece o layout (mapeamento automático)

    @property
    def label(self):
        return f"{self.index}: {self.name} [{'mapeado' if self.mapped else 'genérico'}]"

    @property
    def kind(self):
        return "mapeado" if self.mapped else "genérico"


def without_virtual_pad(devices):
    return [d for d in devices if (d.vid, d.pid) != VIRTUAL_XBOX360]


def device_keys(devices):
    """Chave estável por controle: (vid, pid, nome, n-ésima ocorrência).
    Os índices SDL mudam a cada plugada; a chave não."""
    seen, out = {}, []
    for d in devices:
        base = (d.vid, d.pid, d.name)
        n = seen.get(base, 0)
        seen[base] = n + 1
        out.append((base + (n,), d))
    return out
