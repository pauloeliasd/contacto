"""Boris, el encargado del laboratorio: pelo negro, barba, sonrisa enorme y polerón malva.

Es un personaje dibujado por código en pixel art, en el mapa y en el retrato de su mesa.
"""

import math
import random
from functools import lru_cache

import pygame

from . import paleta as P
from .fuente import escribir, render
from .laboratorio import item_chico

ANCHO, ALTO = 104, 142
LINEA = (30, 18, 30)
PIEL = P._c("7a4030", "a8644a", "cf8c66", "e8ae84", "f7cda4")
PELO = P._c("0e0d14", "1d1c26", "34343f", "5a5b66")
BARBA = P._c("2a1c1c", "4a3230", "74503f")
TELA = P._c("44293a", "63404f", "8a5d6c", "a87a88", "c49aa4")
MADERA = P._c("3a1a18", "6b2f2a", "95493d", "c47a66")
MURO = P._c("1c2560", "2b3890", "3a4bb0", "6f80d8")


def _forma(s, color, puntos, borde=LINEA) -> None:
    pygame.draw.polygon(s, color, puntos)
    if borde:
        pygame.draw.lines(s, borde, True, puntos)


def _fondo(s) -> None:
    """Muro azul con dibujos de tiza y una pizarra con apuntes."""
    azar = random.Random(3)
    for y in range(ALTO):
        for x in range(ANCHO):
            s.set_at((x, y), P.trama(MURO[:3], 1.7 - y / 110 + x / 300, x, y))
    for _ in range(26):
        x, y = azar.randint(84, 102), azar.randint(0, 50)
        pygame.draw.line(s, MURO[3], (x, y), (x, y + azar.randint(2, 6)))
    # Flor de tiza.
    pygame.draw.lines(s, (110, 170, 150), False, [(9, 44), (10, 30), (14, 20)])
    for a in range(5):
        pygame.draw.circle(s, (164, 120, 214), (14 + round(4 * math.cos(a * 1.257)), 15 + round(4 * math.sin(a * 1.257))), 2)
    s.fill((240, 214, 90), (13, 14, 3, 3))
    # Matraz de tiza.
    pygame.draw.lines(s, (214, 220, 120), True, [(29, 6), (33, 6), (33, 12), (37, 20), (25, 20), (29, 12)])
    pygame.draw.line(s, (214, 220, 120), (27, 16), (35, 16))
    _forma(s, (222, 228, 240), [(3, 47), (33, 48), (32, 104), (2, 102)], (124, 134, 160))
    for i in range(9):
        x, y = 6, 52 + i * 5
        color = ((206, 60, 50), (60, 70, 96), (206, 60, 50))[i % 3]
        while x < 27:
            largo = azar.randint(1, 5)
            pygame.draw.line(s, color, (x, y + azar.randint(-1, 1)), (x + largo, y))
            x += largo + 2


def _cuerpo(s) -> None:
    # Capucha detrás del cuello.
    _forma(s, TELA[1], [(36, 62), (44, 55), (74, 55), (83, 63), (84, 74), (70, 84), (50, 84), (36, 74)])
    # Polerón: hombros anchos y mangas.
    _forma(s, TELA[3], [(37, 70), (18, 78), (8, 90), (1, 116), (0, 141), (103, 141), (103, 100), (97, 86), (84, 74), (60, 84)])
    # Sombra del lado derecho y pliegues.
    _forma(s, TELA[2], [(66, 84), (84, 75), (96, 86), (102, 100), (103, 141), (72, 141), (76, 108)], None)
    _forma(s, TELA[1], [(84, 76), (96, 87), (102, 101), (102, 141), (90, 141), (92, 112), (86, 94)], None)
    for a, b, c in (((14, 92), (11, 108), TELA[1]), ((20, 100), (18, 112), TELA[2]), ((34, 86), (33, 104), TELA[4]), ((90, 100), (84, 112), TELA[0]), ((97, 104), (88, 124), TELA[0]), ((80, 92), (82, 106), TELA[1])):
        pygame.draw.line(s, c, a, b)
    pygame.draw.lines(s, TELA[4], False, [(19, 80), (10, 91), (4, 112)])
    # Borde de la capucha y forro.
    _forma(s, TELA[2], [(37, 66), (44, 76), (58, 84), (74, 78), (83, 66), (84, 75), (72, 87), (58, 91), (44, 84), (36, 75)])
    pygame.draw.lines(s, TELA[4], False, [(38, 73), (46, 82), (58, 88)])
    _forma(s, (120, 88, 48), [(44, 66), (50, 74), (58, 80), (68, 76), (75, 66), (72, 62), (48, 62)])
    # Cordones y bordado en el pecho.
    for x, y in ((46, 87), (68, 88)):
        pygame.draw.line(s, TELA[0], (x + 1, y), (x + 1, y + 18))
        pygame.draw.line(s, TELA[4], (x, y), (x, y + 18))
        s.fill(P.CROMO[3], (x, y + 18, 1, 2))
    for x, y, w, h in ((74, 100, 5, 1), (76, 98, 1, 6), (74, 104, 5, 1), (75, 107, 3, 3)):
        s.fill(TELA[0], (x, y, w, h))


def _cabeza(s, parpadea: bool, habla: bool) -> None:
    _forma(s, PIEL[1], [(50, 58), (70, 58), (69, 72), (59, 78), (51, 72)])
    # Orejas.
    for x in (39, 77):
        pygame.draw.ellipse(s, LINEA, (x, 36, 6, 12))
        pygame.draw.ellipse(s, PIEL[2], (x + 1, 37, 4, 10))
    cara = [(42, 22), (78, 22), (79, 44), (77, 55), (71, 65), (63, 70), (56, 70), (48, 65), (43, 55), (41, 44)]
    _forma(s, PIEL[3], cara)
    # Luz a la izquierda y sombra a la derecha.
    _forma(s, PIEL[4], [(45, 25), (62, 25), (58, 32), (47, 33)], None)
    pygame.draw.ellipse(s, PIEL[4], (46, 45, 8, 6))
    _forma(s, PIEL[2], [(73, 24), (77, 24), (78, 44), (76, 54), (71, 63), (69, 58), (73, 48), (71, 38)], None)
    # Barba corta: más densa en el mentón.
    barba = [(42, 47), (45, 52), (48, 53), (52, 51), (58, 50), (62, 50), (68, 51), (72, 53), (75, 52), (78, 47), (76, 56), (71, 65), (63, 70), (56, 70), (48, 65), (43, 56)]
    _forma(s, BARBA[1], barba, None)
    for x, y in ((x, y) for y in range(47, 71) for x in range(42, 79)):
        if s.get_at((x, y))[:3] == BARBA[1] and (x * 7 + y * 5) % 11 < 4:
            s.set_at((x, y), BARBA[2] if y < 60 else BARBA[0])
    # Boca abierta en una gran sonrisa.
    fondo = 63 if habla else 61
    _forma(s, (92, 26, 34), [(49, 53), (55, 55), (65, 55), (72, 53), (70, 59), (65, fondo), (56, fondo), (51, 59)])
    _forma(s, (250, 246, 238), [(51, 54), (55, 56), (65, 56), (70, 54), (68, 58), (64, 59), (56, 59), (53, 58)], None)
    for x in (56, 60, 64):
        pygame.draw.line(s, (214, 206, 204), (x, 56), (x, 58))
    pygame.draw.line(s, (206, 110, 104), (56, fondo - 1), (64, fondo - 1))
    # Mejillas que suben con la sonrisa.
    pygame.draw.lines(s, PIEL[1], False, [(50, 47), (47, 50), (47, 54)])
    pygame.draw.lines(s, PIEL[1], False, [(70, 47), (73, 50), (73, 54)])
    # Nariz.
    pygame.draw.line(s, PIEL[4], (59, 36), (58, 46), 2)
    pygame.draw.lines(s, PIEL[1], False, [(62, 38), (63, 45), (65, 48), (62, 50), (57, 50), (55, 48)])
    s.fill(PIEL[0], (57, 49, 2, 1))
    s.fill(PIEL[0], (62, 49, 2, 1))
    # Ojos entrecerrados por la risa, y cejas gruesas.
    for x in (46, 64):
        if parpadea:
            pygame.draw.lines(s, LINEA, False, [(x, 40), (x + 4, 41), (x + 9, 40)])
        else:
            pygame.draw.ellipse(s, (250, 246, 238), (x, 37, 10, 5))
            pygame.draw.rect(s, (58, 32, 26), (x + 3, 37, 4, 5))
            s.fill(P.BLANCO, (x + 4, 38, 1, 1))
            pygame.draw.lines(s, LINEA, False, [(x - 1, 39), (x + 2, 37), (x + 7, 36), (x + 10, 39)])
        pygame.draw.line(s, PIEL[1], (x + 1, 43), (x + 8, 43))
    _forma(s, PELO[1], [(44, 33), (49, 30), (56, 31), (56, 33), (49, 33)], None)
    _forma(s, PELO[1], [(64, 31), (71, 29), (77, 32), (77, 34), (71, 32), (64, 33)], None)
    # Pelo corto y abultado, con mechones al frente.
    pelo = [(41, 44), (38, 34), (38, 20), (42, 11), (49, 5), (59, 2), (69, 4), (77, 9), (82, 18), (82, 32), (79, 44), (77, 34), (76, 25), (72, 21), (68, 23), (64, 20), (59, 23), (55, 21), (51, 24), (47, 22), (44, 27), (43, 36)]
    _forma(s, PELO[1], pelo)
    azar = random.Random(7)
    for _ in range(46):
        x, y = azar.randint(41, 78), azar.randint(5, 20)
        if s.get_at((x, y))[:3] == PELO[1]:
            pygame.draw.line(s, azar.choice((PELO[0], PELO[2], PELO[2], PELO[3])), (x, y), (x + azar.randint(-2, 2), y + 2))


def _cuadro(s) -> None:
    """Cuadro con un matraz, que sostiene con la mano."""
    esquinas = [(12, 112), (66, 100), (74, 136), (20, 149)]
    _forma(s, MADERA[1], esquinas)
    adentro = [(17, 115), (63, 105), (69, 133), (23, 144)]
    _forma(s, (226, 216, 190), adentro, MADERA[0])
    pygame.draw.line(s, MADERA[3], (14, 113), (65, 102))
    pygame.draw.line(s, MADERA[2], (67, 103), (73, 133))
    matraz = [(39, 114), (44, 113), (45, 119), (54, 133), (33, 138), (40, 120)]
    _forma(s, P.CRISTAL[4], matraz)
    _forma(s, P.JADE[1], [(39, 127), (49, 125), (53, 132), (35, 136)], None)
    for x, y in ((41, 130), (46, 128), (45, 132)):
        s.fill(P.JADE[3], (x, y, 1, 1))
    for y in (120, 124, 128):
        pygame.draw.line(s, (150, 130, 110), (23, y), (31, y - 2))
    # Mano sobre el marco.
    _forma(s, TELA[3], [(1, 104), (12, 98), (18, 106), (10, 118), (0, 118)])
    for i in range(4):
        pygame.draw.ellipse(s, LINEA, (13 + i * 5, 103 - i, 7, 13))
        pygame.draw.ellipse(s, PIEL[3 if i < 3 else 2], (14 + i * 5, 104 - i, 5, 11))
    pygame.draw.ellipse(s, PIEL[3], (11, 101, 19, 8))


@lru_cache(maxsize=4)
def retrato(parpadea: bool, habla: bool) -> pygame.Surface:
    s = pygame.Surface((ANCHO, ALTO))
    _fondo(s)
    _cuerpo(s)
    _cabeza(s, parpadea, habla)
    _cuadro(s)
    return pygame.transform.scale(s, (ANCHO * 2, ALTO * 2))


# --- En el laboratorio: cuerpo entero, con la misma cara del retrato ---

_COLORES = {
    "X": LINEA, "k": PELO[1], "K": PELO[3], "s": PIEL[3], "l": PIEL[4], "d": PIEL[2], "b": BARBA[1], "B": BARBA[2],
    "w": (250, 246, 238), "r": (150, 52, 56), "e": (58, 32, 26), "o": PIEL[2],
}
_FRENTE = (
    "......XXXXXXX......", "....XXkkKKkkkXX....", "..XXkkKkkkkKkkkXX..", ".XkkKkkkkkkkkKkkkX.", ".XkkkkkkKkkkkkkkkX.",
    ".XkkkkkkkkkkkkkkkX.", ".XkkksskkkskkskkkX.", ".XkkslllsssssdkkkX.", ".XkskkkkssskkkkdkX.", "XokslllssssssssdkoX",
    "XokweewsssweewddkoX", "XokweewsdsweewddkoX", ".XbsllssdddsssddbX.", ".XbbBbbbbbbbbBbbbX.", ".XbbwwwwwwwwwwwbbX.",
    "..XbrwwwwwwwwwrbX..", "..XbbrrrrrrrrrbbX..", "...XbBbbbbbbbBbX...", "....XXbbBbBbbXX....", "......XXXXXXX......",
)
_PERFIL = (
    ".....XXXXXXX.......", "...XXkkKkkkkXX.....", "..XkkKkkkkKkkkXX...", ".XkkkkkkkkkkkkkkX..", ".XkKkkkkkKkkkkkkX..",
    ".XkkkkkkkkkkkkkkX..", ".XkkkkkkkkksskksX..", ".XkkkkkkkksssllsX..", ".XkkkkkkkksskkkkX..", ".XkkkkookksssslsX..",
    ".XkkkoddoksssweeX..", ".XkkkoddoksssweesX.", "..XkkkoobsssslldsX.", "..XkkkkbbbbbbbbbX..", "...XkkbbbbbwwwwwX..",
    "...XXbbbbbbrwwwwX..", "....XbbBbbbbrrrX...", "....XXbbbbBbbbbX...", "......XXbbbbbXX....", "........XXXXX......",
)
_ESPALDA = tuple(
    fila if f < 6 else "".join("k" if letra in "sldbBwrekK" else letra for letra in fila) for f, fila in enumerate(_FRENTE)
)
PANTALON = P._c("2c3452", "46537c")
SPRITE = (44, 54)


def _cabeza_chica(s, filas, x: int, y: int, parpadea: bool) -> None:
    for f, fila in enumerate(filas):
        for c, letra in enumerate(fila):
            if parpadea and f in (10, 11) and letra in "we":
                letra = "X" if f == 11 else "d"
            if letra != ".":
                s.set_at((x + c, y + f), _COLORES[letra])


def _brazo(s, hombro, mano, color) -> None:
    pygame.draw.line(s, LINEA, hombro, mano, 7)
    pygame.draw.circle(s, LINEA, mano, 3)
    pygame.draw.line(s, color, hombro, mano, 4)
    pygame.draw.circle(s, PIEL[3], mano, 2)


@lru_cache(maxsize=256)
def _sprite(lado: str, paso: int, gesto: str, cuadro: int, parpadea: bool) -> pygame.Surface:
    """`paso` 0 a 3 al caminar y -1 quieto. `gesto`: nada, lleva (algo en las manos) o usa (trabaja)."""
    s = pygame.Surface(SPRITE, pygame.SRCALPHA)
    cx, pie = SPRITE[0] // 2, SPRITE[1] - 3
    sube = 1 if paso in (1, 3) else 0
    perfil = lado == "perfil"
    # Piernas y zapatillas.
    for i, dx in enumerate((-4, 4)):
        alza = 2 if paso == (1 if i else 3) else 0
        avance = {1: 4, 3: -4}.get(paso, 0) * (1 if i else -1) if perfil else 0
        x = cx + (dx // 2 if perfil else dx) + avance
        pygame.draw.rect(s, LINEA, (x - 3, pie - 13, 7, 13 - alza))
        pygame.draw.rect(s, PANTALON[1 if i == 0 else 0], (x - 2, pie - 13, 5, 10 - alza))
        pygame.draw.rect(s, LINEA, (x - 4, pie - 3 - alza, 9 if perfil else 8, 4), border_radius=1)
        pygame.draw.line(s, P.BLANCO, (x - 3, pie - alza), (x + (4 if perfil else 2), pie - alza))
    y = pie - 28 - sube
    ancho = 15 if perfil else 21
    cuerpo = pygame.Rect(cx - ancho // 2, y, ancho, 18)
    vaiven = {1: 3, 3: -3}.get(paso, 0)
    agita = (-1, 1)[cuadro % 2] * 2
    brazos = []
    if perfil:
        mano = {"lleva": (cx + 11, y + 10), "usa": (cx + 13, y + 7 + agita)}.get(gesto, (cx + vaiven, y + 16))
        brazos.append(((cx - 1, y + 6), mano, TELA[4]))
    else:
        for i in (-1, 1):
            if gesto == "lleva":
                mano = (cx + i * 5, y + 11)
            elif gesto == "usa":
                mano = (cx + i * 7, y + (11 if lado == "frente" else 2) + agita * i)
            else:
                mano = (cx + i * 12, y + 15 + (vaiven * i) // 2)
            brazos.append(((cx + i * 9, y + 6), mano, TELA[3 if i < 0 else 2]))
    if lado == "espalda":
        for b in brazos:
            _brazo(s, *b)
    # Polerón malva: sombra a la derecha, bolsillo, cordones y bordado.
    pygame.draw.rect(s, LINEA, cuerpo.inflate(2, 2), border_radius=6)
    pygame.draw.rect(s, TELA[3], cuerpo, border_radius=5)
    pygame.draw.rect(s, TELA[2], (cuerpo.right - 6, y + 2, 6, 15), border_radius=3)
    pygame.draw.line(s, TELA[1], (cuerpo.x + 1, cuerpo.bottom - 2), (cuerpo.right - 2, cuerpo.bottom - 2))
    if lado == "frente":
        pygame.draw.rect(s, TELA[2], (cx - 6, y + 11, 13, 5), border_radius=2)
        for dx in (-3, 3):
            pygame.draw.line(s, TELA[0], (cx + dx, y + 4), (cx + dx, y + 9))
        s.fill(TELA[0], (cx + 6, y + 6, 1, 4))
        s.fill(TELA[0], (cx + 5, y + 7, 3, 1))
    if lado != "espalda":
        for b in brazos:
            _brazo(s, *b)
    # Capucha caída.
    capucha = pygame.Rect(cx - ancho // 2, y - 2, ancho, 12 if lado == "espalda" else 6)
    pygame.draw.ellipse(s, LINEA, capucha.inflate(2, 2))
    pygame.draw.ellipse(s, TELA[2 if lado == "espalda" else 1], capucha)
    _cabeza_chica(s, {"frente": _FRENTE, "espalda": _ESPALDA, "perfil": _PERFIL}[lado], cx - 9, y - 18 + (1 if paso < 0 and gesto == "nada" and cuadro % 2 else 0), parpadea)
    return s


def en_el_mapa(s, x: int, y: int, t: float, mira, anda: bool, usa: bool, lleva: str | None) -> None:
    """Boris de cuerpo entero. (x, y) es su centro en el piso; `lleva` es lo que carga en las manos."""
    lado = "perfil" if abs(mira[0]) > abs(mira[1]) else "frente" if mira[1] > 0 else "espalda"
    gesto = "usa" if usa else "lleva" if lleva else "nada"
    img = _sprite(lado, int(t * 9) % 4 if anda else -1, gesto, int(t * (6 if usa else 1.6)) % 2, (t * 0.31) % 1 < 0.05)
    izquierda = lado == "perfil" and mira[0] < 0
    pygame.draw.ellipse(s, P.SOMBRA, (x - 12, y + 3, 25, 9))
    s.blit(pygame.transform.flip(img, True, False) if izquierda else img, (x - SPRITE[0] // 2, y + 12 - SPRITE[1]))
    if lleva and lado != "espalda":
        item_chico(s, lleva, x + (0 if lado == "frente" else -13 if izquierda else 13), y - 13)


def bocadillo(s, texto: str, x: int, y: int) -> None:
    """Globo de diálogo sobre su cabeza. (x, y) es la punta."""
    r = pygame.Rect(0, 0, render(texto, P.TINTA[0], 1, None).get_width() + 12, 15)
    r.midbottom = (x, y - 5)
    r.clamp_ip(s.get_rect())
    pygame.draw.polygon(s, P.NEGRO, [(x - 5, r.bottom - 1), (x + 5, r.bottom - 1), (x, y + 1)])
    pygame.draw.rect(s, P.NEGRO, r.inflate(2, 2), border_radius=5)
    pygame.draw.rect(s, P.BLANCO, r, border_radius=4)
    pygame.draw.polygon(s, P.BLANCO, [(x - 3, r.bottom - 1), (x + 3, r.bottom - 1), (x, y - 2)])
    escribir(s, texto, *r.center, P.TINTA[0], 1)
