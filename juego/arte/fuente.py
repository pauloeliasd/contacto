"""Fuente propia de 5x7 píxeles, solo mayúsculas, con tildes. Cada letra son columnas; bit 0 arriba."""

import unicodedata
from functools import lru_cache

import pygame

_LETRAS = {
    "0": "3E5149453E", "1": "427F40", "2": "6251494946", "3": "2141454B31", "4": "1814127F10",
    "5": "2745454539", "6": "3C4A494930", "7": "0171090503", "8": "3649494936", "9": "064949291E",
    "A": "7E1111117E", "B": "7F49494936", "C": "3E41414122", "D": "7F4141221C", "E": "7F49494941",
    "F": "7F09090901", "G": "3E4149497A", "H": "7F0808087F", "I": "417F41", "J": "2040413F01",
    "K": "7F08142241", "L": "7F40404040", "M": "7F020C027F", "N": "7F0408107F", "O": "3E4141413E",
    "P": "7F09090906", "Q": "3E4151215E", "R": "7F09192946", "S": "4649494931", "T": "01017F0101",
    "U": "3F4040403F", "V": "1F2040201F", "W": "3F4038403F", "X": "6314081463", "Y": "0708700807",
    "Z": "6151494543", ".": "6060", ",": "5030", ":": "3636", "!": "5F", "¡": "7D", "?": "0201510906",
    "¿": "3048454020", "-": "080808", "+": "08083E0808", "/": "2010080402", "%": "2313086462", "=": "14141414", ";": "5636", "°": "06090906",
    "(": "1C2241", ")": "41221C", "·": "08", ">": "7F3E1C08", " ": "000000",
}
# Marcas sobre la letra: (columna, fila) dentro de los 2 píxeles superiores.
_TILDES = {"\u0301": ((2, 1), (3, 0)), "\u0303": ((0, 1), (1, 0), (2, 1), (3, 0)), "\u0308": ((1, 0), (3, 0))}
ALTO = 9


@lru_cache(maxsize=256)
def _mascara(texto: str) -> pygame.Surface:
    puntos: list[tuple[int, int]] = []
    x = ancho = 0
    for letra in unicodedata.normalize("NFD", texto.upper()):
        if letra in _TILDES:
            # Las tildes de la I, que es angosta, van una columna más a la izquierda.
            corrimiento = -1 if ancho == 3 else 0
            puntos += [(x - ancho - 1 + dx + corrimiento, dy) for dx, dy in _TILDES[letra]]
            continue
        columnas = bytes.fromhex(_LETRAS.get(letra, _LETRAS["?"]))
        ancho = len(columnas)
        for dx, bits in enumerate(columnas):
            puntos += [(x + dx, dy + 2) for dy in range(7) if bits >> dy & 1]
        x += ancho + 1
    s = pygame.Surface((max(1, x - 1), ALTO), pygame.SRCALPHA)
    for p in puntos:
        s.set_at(p, (255, 255, 255))
    return s


@lru_cache(maxsize=256)
def render(texto: str, color: tuple, escala: int = 1, borde: tuple | None = None) -> pygame.Surface:
    m = _mascara(texto)
    m = pygame.transform.scale(m, (m.get_width() * escala, m.get_height() * escala))
    s = pygame.Surface((m.get_width() + 2, m.get_height() + 2), pygame.SRCALPHA)

    def tinta(c: tuple) -> pygame.Surface:
        t = m.copy()
        t.fill(c, special_flags=pygame.BLEND_RGB_MULT)
        return t

    if borde:
        sombra = tinta(borde)
        for dx in range(3):
            for dy in range(3):
                s.blit(sombra, (dx, dy))
    s.blit(tinta(color), (1, 1))
    return s


def escribir(destino, texto, x, y, color, escala=1, borde=None, ancla="centro") -> None:
    """Escribe con `y` al centro. Ancla horizontal: izquierda, centro o derecha."""
    s = render(texto, color, escala, borde)
    corrimiento = {"izquierda": 0, "centro": s.get_width() // 2, "derecha": s.get_width()}[ancla]
    destino.blit(s, (int(x) - corrimiento, int(y) - s.get_height() // 2))


def partir(texto: str, ancho: int, escala: int = 1) -> list[str]:
    """Divide en líneas que caben en `ancho` píxeles."""
    lineas: list[str] = []
    for palabra in texto.split():
        prueba = f"{lineas[-1]} {palabra}" if lineas else palabra
        if lineas and _mascara(prueba).get_width() * escala <= ancho:
            lineas[-1] = prueba
        else:
            lineas.append(palabra)
    return lineas
