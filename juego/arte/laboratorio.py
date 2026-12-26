"""El laboratorio de Boris: lo pintado en muro y piso, y los muebles donde trabaja."""

import math
import random
from functools import lru_cache

import pygame

from ..nucleo.mapa import LABORATORIO, MUEBLES, T
from ..nucleo.medicina import QUIMICOS
from . import paleta as P
from .fuente import escribir
from .objetos import corazon, item

MADERA = P._c("5a3a2c", "8a5c42", "b07c58", "d0a27a")
METAL = P._c("5c7468", "78928c", "b0c8b6", "dcebdc")
# Franja de seguridad en cada entrada: arriba, izquierda y derecha.
_ENTRADAS = (
    ((LABORATORIO.x + 6) * T, LABORATORIO.y * T - 6, 3 * T, 6),
    (LABORATORIO.x * T - 6, (LABORATORIO.y + 2) * T, 6, 3 * T),
    ((LABORATORIO.x + LABORATORIO.ancho) * T, (LABORATORIO.y + 2) * T, 6, 3 * T),
)


def _caja(s, color, r, radio: int = 3) -> None:
    pygame.draw.rect(s, P.NEGRO, pygame.Rect(r).inflate(4, 4), border_radius=radio + 1)
    pygame.draw.rect(s, color, r, border_radius=radio)


def _frasco(s, x: int, base: int, color, alto: int = 11, ancho: int = 8) -> None:
    pygame.draw.rect(s, P.NEGRO, (x, base - alto, ancho, alto), border_radius=2)
    pygame.draw.rect(s, P.CRISTAL[4], (x + 1, base - alto + 2, ancho - 2, alto - 3))
    if color:
        pygame.draw.rect(s, color, (x + 1, base - alto + 5, ancho - 2, alto - 6))
    pygame.draw.rect(s, P.AZUL, (x + 1, base - alto - 1, ancho - 2, 2))


def pintar(s: pygame.Surface) -> None:
    """Lo que no tapa a nadie: alfombra, pizarra, afiche, repisa, cables y franjas."""
    muro, x0 = LABORATORIO.y * T, LABORATORIO.x * T
    # Alfombra redonda en el centro, con un matraz.
    pygame.draw.ellipse(s, P.JADE[1], (x0 + 168, muro + 116, 116, 62))
    pygame.draw.ellipse(s, P.JADE[3], (x0 + 171, muro + 119, 110, 56))
    pygame.draw.ellipse(s, P.JADE[2], (x0 + 178, muro + 124, 96, 46))
    pygame.draw.polygon(s, P.JADE[3], [(x0 + 221, muro + 130), (x0 + 231, muro + 130), (x0 + 231, muro + 142), (x0 + 246, muro + 162), (x0 + 206, muro + 162), (x0 + 221, muro + 142)])
    pygame.draw.polygon(s, P.JADE[1], [(x0 + 220, muro + 148), (x0 + 232, muro + 148), (x0 + 241, muro + 159), (x0 + 211, muro + 159)])
    # Cable del microscopio al muro.
    pygame.draw.lines(s, METAL[0], False, [(x0 + 498, muro + 200), (x0 + 505, muro + 200), (x0 + 505, muro + 168), (x0 + 511, muro + 168)], 2)
    # Pizarra con apuntes rojos y un matraz de tiza, como la del retrato.
    x = int(MUEBLES["pizarra"].x)
    _caja(s, MADERA[1], (x - 40, muro - 30, 80, 27))
    pygame.draw.rect(s, (43, 56, 144), (x - 37, muro - 28, 74, 22))
    azar = random.Random(4)
    for i in range(4):
        y, px = muro - 25 + i * 5, x - 33
        while px < x + 8:
            largo = azar.randint(2, 6)
            pygame.draw.line(s, ((236, 120, 110), (214, 224, 250))[i % 2], (px, y + azar.randint(0, 1)), (px + largo, y))
            px += largo + 3
    pygame.draw.lines(s, (232, 230, 140), True, [(x + 20, muro - 26), (x + 25, muro - 26), (x + 25, muro - 19), (x + 31, muro - 10), (x + 14, muro - 10), (x + 20, muro - 19)])
    pygame.draw.rect(s, MADERA[3], (x - 36, muro - 5, 72, 2))
    for dx, color in ((-20, P.BLANCO), (-12, (236, 120, 110)), (10, (232, 230, 140))):
        s.fill(color, (x + dx, muro - 6, 5, 2))
    # Afiche del ojo y repisa, entre los libros y la puerta.
    _caja(s, P.BLANCO, (x0 + 120, muro - 29, 24, 25), 1)
    pygame.draw.ellipse(s, P.CELESTE[1], (x0 + 123, muro - 24, 18, 11))
    pygame.draw.circle(s, P.AZUL, (x0 + 132, muro - 19), 4)
    pygame.draw.circle(s, P.NEGRO, (x0 + 132, muro - 19), 2)
    for i in range(2):
        pygame.draw.line(s, P.TINTA[2], (x0 + 124, muro - 10 + i * 3), (x0 + 139 - i * 4, muro - 10 + i * 3))
    pygame.draw.rect(s, P.NEGRO, (x0 + 151, muro - 10, 36, 5))
    pygame.draw.rect(s, MADERA[2], (x0 + 152, muro - 9, 34, 3))
    for i, color in enumerate((P.ROSA[1], P.DORADO[1], P.VERDE[3])):
        _frasco(s, x0 + 154 + i * 11, muro - 10, color)
    # Reloj sobre la puerta derecha del muro.
    pygame.draw.circle(s, P.NEGRO, (x0 + 306, muro - 17), 8)
    pygame.draw.circle(s, P.BLANCO, (x0 + 306, muro - 17), 6)
    pygame.draw.lines(s, P.NEGRO, False, [(x0 + 306, muro - 21), (x0 + 306, muro - 17), (x0 + 309, muro - 16)])
    for x, y, w, h in _ENTRADAS:
        franja = pygame.Rect(x, y, w, h)
        for k in range(0, max(w, h), 8):
            trozo = pygame.Rect(x + (k if w > h else 0), y + (k if h > w else 0), 8, 8).clip(franja)
            s.fill(P.DORADO[2] if k // 8 % 2 else P.NEGRO, trozo)


# --- Muebles: cada uno sobre un lienzo de 150x110 cuyo punto (75, 70) es el centro de su borde superior. ---

OX, OY = 75, 70


def _mesa(s) -> None:
    r = pygame.Rect(OX - 64, OY - 4, 128, 38)
    pygame.draw.rect(s, (*P.SOMBRA, 200), r.inflate(4, 4).move(3, 4), border_radius=4)
    _caja(s, METAL[1], r)
    pygame.draw.rect(s, METAL[2], (r.x, r.y, r.w, 22), border_radius=3)
    pygame.draw.line(s, METAL[3], (r.x + 3, r.y + 1), (r.right - 4, r.y + 1))
    for i in range(4):
        pygame.draw.rect(s, METAL[0], (r.x + 4 + i * 31, r.bottom - 13, 27, 11), border_radius=1)
        pygame.draw.rect(s, METAL[3], (r.x + 14 + i * 31, r.bottom - 9, 7, 2))
    # Bandeja donde queda lo preparado.
    _caja(s, P.BLANCO, (OX - 12, OY + 1, 26, 12), 2)
    pygame.draw.rect(s, P.JADE[3], (OX - 10, OY + 3, 22, 8), border_radius=2)
    # Balanza y gradilla con tubos.
    pygame.draw.rect(s, P.NEGRO, (OX + 22, OY + 5, 21, 7), border_radius=2)
    pygame.draw.rect(s, P.CROMO[3], (OX + 24, OY + 6, 17, 4))
    pygame.draw.line(s, P.NEGRO, (OX + 32, OY - 6), (OX + 32, OY + 5), 3)
    pygame.draw.line(s, P.DORADO[1], (OX + 23, OY - 6), (OX + 42, OY - 6), 2)
    for x in (OX + 23, OX + 42):
        pygame.draw.ellipse(s, P.NEGRO, (x - 5, OY - 3, 11, 5))
        pygame.draw.ellipse(s, P.DORADO[2], (x - 4, OY - 2, 9, 3))
    for i, color in enumerate((P.ROSA[1], P.CRISTAL[2], P.VERDE[3])):
        pygame.draw.rect(s, P.NEGRO, (OX + 47 + i * 5, OY - 6, 5, 15), border_radius=2)
        pygame.draw.rect(s, color, (OX + 48 + i * 5, OY - 1, 3, 9))
    pygame.draw.rect(s, MADERA[2], (OX + 45, OY + 3, 18, 4))
    # Cuaderno abierto.
    pygame.draw.polygon(s, P.NEGRO, [(OX - 60, OY + 1), (OX - 44, OY + 1), (OX - 42, OY + 13), (OX - 63, OY + 13)])
    pygame.draw.polygon(s, P.BLANCO, [(OX - 58, OY + 2), (OX - 46, OY + 2), (OX - 44, OY + 11), (OX - 61, OY + 11)])
    for i in range(3):
        pygame.draw.line(s, P.ROJO if i % 2 else P.TINTA[2], (OX - 58, OY + 4 + i * 3), (OX - 48, OY + 4 + i * 3))


def _armario(s) -> None:
    r = pygame.Rect(OX - 39, OY - 44, 78, 58)
    pygame.draw.rect(s, (*P.SOMBRA, 200), r.move(4, 5), border_radius=3)
    _caja(s, MADERA[1], r)
    pygame.draw.rect(s, MADERA[3], (r.x, r.y, r.w, 4), border_radius=2)
    for i in range(2):
        pygame.draw.rect(s, MADERA[0], (r.x + 4, r.y + 7 + i * 19, r.w - 8, 16))
        pygame.draw.rect(s, MADERA[3], (r.x + 3, r.y + 22 + i * 19, r.w - 6, 3))
    for i in range(2):
        pygame.draw.rect(s, MADERA[2], (r.x + 4 + i * 36, r.bottom - 12, 34, 10), border_radius=1)
        s.fill(P.DORADO[2], (r.x + 19 + i * 36, r.bottom - 8, 4, 2))


def _alambique(s) -> None:
    r = pygame.Rect(OX - 30, OY + 4, 60, 24)
    pygame.draw.rect(s, (*P.SOMBRA, 200), r.move(4, 5), border_radius=3)
    _caja(s, METAL[1], r)
    pygame.draw.rect(s, METAL[2], (r.x, r.y, r.w, 9), border_radius=2)
    for i in range(2):
        pygame.draw.circle(s, P.NEGRO, (r.x + 12 + i * 10, r.bottom - 7), 3)
        pygame.draw.circle(s, (P.ROSA[1], P.DORADO[1])[i], (r.x + 12 + i * 10, r.bottom - 7), 2)
    # Matraz grande, serpentín y vaso que recibe las gotas.
    x = OX + 12
    pygame.draw.rect(s, P.NEGRO, (x - 9, OY - 1, 19, 7), border_radius=2)
    pygame.draw.circle(s, P.NEGRO, (x, OY - 14), 15)
    pygame.draw.rect(s, P.NEGRO, (x - 5, OY - 40, 11, 16))
    pygame.draw.circle(s, P.CRISTAL[4], (x, OY - 14), 13)
    pygame.draw.rect(s, P.CRISTAL[4], (x - 3, OY - 38, 7, 16))
    tubo = [(x, OY - 37), (x - 18, OY - 40), (x - 24, OY - 32), (x - 18, OY - 27), (x - 30, OY - 23), (x - 20, OY - 18), (x - 28, OY - 14), (x - 28, OY - 10)]
    pygame.draw.lines(s, P.NEGRO, False, tubo, 5)
    pygame.draw.lines(s, P.CRISTAL[3], False, tubo, 3)
    pygame.draw.rect(s, P.NEGRO, (x - 36, OY - 8, 16, 15), border_radius=2)
    pygame.draw.rect(s, P.CRISTAL[4], (x - 34, OY - 7, 12, 12))


def _microscopio(s) -> None:
    r = pygame.Rect(OX - 36, OY - 2, 72, 32)
    pygame.draw.rect(s, (*P.SOMBRA, 200), r.move(4, 5), border_radius=3)
    _caja(s, MADERA[1], r)
    pygame.draw.rect(s, MADERA[2], (r.x, r.y, r.w, 17), border_radius=2)
    pygame.draw.line(s, MADERA[3], (r.x + 2, r.y + 1), (r.right - 3, r.y + 1))
    for i in range(2):
        pygame.draw.rect(s, MADERA[2], (r.x + 4 + i * 34, r.bottom - 12, 30, 9), border_radius=1)
        s.fill(P.DORADO[2], (r.x + 17 + i * 34, r.bottom - 8, 4, 2))
    # Microscopio al centro, centrífuga a la izquierda y placas a la derecha.
    pygame.draw.rect(s, P.NEGRO, (OX - 9, OY + 5, 19, 6), border_radius=2)
    pygame.draw.lines(s, P.NEGRO, False, [(OX + 7, OY + 6), (OX + 9, OY - 4), (OX + 3, OY - 11)], 6)
    pygame.draw.lines(s, P.CROMO[3], False, [(OX + 7, OY + 6), (OX + 9, OY - 4), (OX + 3, OY - 11)], 3)
    pygame.draw.line(s, P.NEGRO, (OX + 3, OY - 15), (OX - 2, OY + 1), 8)
    pygame.draw.line(s, P.BLANCO, (OX + 3, OY - 14), (OX - 2, OY), 4)
    pygame.draw.rect(s, P.CROMO[2], (OX - 8, OY + 6, 17, 3))
    _caja(s, P.CROMO[3], (OX - 33, OY - 6, 18, 15), 4)
    pygame.draw.ellipse(s, P.CROMO[1], (OX - 32, OY - 6, 16, 7))
    for i, color in enumerate((P.ROSA[2], P.VERDE[4])):
        pygame.draw.ellipse(s, P.NEGRO, (OX + 16 + i * 6, OY + i * 5, 14, 7))
        pygame.draw.ellipse(s, color, (OX + 18 + i * 6, OY + 1 + i * 5, 10, 4))


def _libros(s) -> None:
    r = pygame.Rect(OX - 36, OY - 40, 72, 54)
    pygame.draw.rect(s, (*P.SOMBRA, 200), r.move(4, 5), border_radius=3)
    _caja(s, MADERA[1], r)
    azar, colores = random.Random(8), (P.ROSA[1], P.AZUL, P.DORADO[1], P.JADE[1], P.MORADO[1], (138, 93, 108), P.HUESO[3])
    for f in range(3):
        base = r.y + 16 + f * 17
        pygame.draw.rect(s, MADERA[0], (r.x + 3, base - 13, r.w - 6, 13))
        x = r.x + 4
        while x < r.right - 9:
            ancho, alto = azar.randint(3, 6), azar.randint(8, 12)
            color = azar.choice(colores)
            pygame.draw.rect(s, P.NEGRO, (x, base - alto, ancho + 1, alto))
            pygame.draw.rect(s, color, (x, base - alto + 1, ancho, alto - 1))
            s.fill(P.BLANCO, (x + 1, base - alto + 3, max(1, ancho - 2), 1))
            x += ancho + (1 if azar.random() < 0.85 else 5)
        pygame.draw.rect(s, MADERA[3], (r.x + 2, base, r.w - 4, 2))


def _cofre(s) -> None:
    """Cofre de vidas: madera con herrajes dorados."""
    r = pygame.Rect(OX - 30, OY - 8, 60, 34)
    pygame.draw.rect(s, (*P.SOMBRA, 200), r.move(4, 5), border_radius=4)
    _caja(s, MADERA[1], r, 4)
    pygame.draw.rect(s, MADERA[2], (r.x, r.y, r.w, 14), border_radius=4)
    pygame.draw.line(s, MADERA[3], (r.x + 4, r.y + 2), (r.right - 5, r.y + 2))
    pygame.draw.line(s, P.NEGRO, (r.x, r.y + 14), (r.right - 1, r.y + 14), 2)
    for x in (r.x + 5, r.right - 10):
        pygame.draw.rect(s, P.DORADO[1], (x, r.y, 5, r.h))
        pygame.draw.line(s, P.DORADO[2], (x + 1, r.y + 1), (x + 1, r.bottom - 2))
    pygame.draw.rect(s, P.NEGRO, (OX - 10, OY - 3, 20, 19), border_radius=3)
    pygame.draw.rect(s, P.ROSA[3], (OX - 8, OY - 1, 16, 15), border_radius=2)
    corazon(s, OX, OY + 6, 1)


def _planta(s) -> None:
    """La flor malva de la pizarra del retrato, en maceta."""
    pygame.draw.ellipse(s, (*P.SOMBRA, 200), (OX - 12, OY + 11, 28, 9))
    pygame.draw.lines(s, P.NEGRO, False, [(OX, OY + 4), (OX - 2, OY - 12), (OX + 1, OY - 24)], 4)
    pygame.draw.lines(s, P.JADE[1], False, [(OX, OY + 4), (OX - 2, OY - 12), (OX + 1, OY - 24)], 2)
    for lado, y in ((-1, -4), (1, -9)):
        pygame.draw.ellipse(s, P.NEGRO, (OX - (12 if lado < 0 else -1), OY + y - 3, 12, 7))
        pygame.draw.ellipse(s, P.JADE[2], (OX - (11 if lado < 0 else -2), OY + y - 2, 10, 5))
    petalos = [(OX + 1 + round(7 * math.cos(a * 1.257 - 1.57)), OY - 26 + round(7 * math.sin(a * 1.257 - 1.57))) for a in range(5)]
    for radio, color in ((6, P.NEGRO), (4, (164, 120, 214))):
        for p in petalos:
            pygame.draw.circle(s, color, p, radio)
    pygame.draw.circle(s, (240, 214, 90), (OX + 1, OY - 26), 4)
    pygame.draw.polygon(s, P.NEGRO, [(OX - 12, OY), (OX + 12, OY), (OX + 8, OY + 18), (OX - 8, OY + 18)])
    pygame.draw.polygon(s, (190, 104, 84), [(OX - 10, OY + 2), (OX + 9, OY + 2), (OX + 6, OY + 16), (OX - 7, OY + 16)])
    pygame.draw.rect(s, (222, 140, 112), (OX - 10, OY + 2, 20, 4))


@lru_cache(maxsize=8)
def _imagen(tipo: str) -> pygame.Surface:
    s = pygame.Surface((150, 110), pygame.SRCALPHA)
    {"mesa": _mesa, "armario": _armario, "alambique": _alambique, "microscopio": _microscopio, "libros": _libros, "planta": _planta, "cofre": _cofre}[tipo](s)
    return s


def profundidad(tipo: str) -> float:
    """Altura con que se ordena frente a los personajes."""
    m = MUEBLES[tipo]
    return m.y + m.alto / 2


def mueble(s, tipo: str, cam, t: float, en_uso: bool, mesa, trabaja: bool, vidas: int = 0) -> None:
    """Un mueble con sus partes móviles. `en_uso`: Boris está ahí."""
    m = MUEBLES[tipo]
    x, y = round(m.x) - cam[0], round(m.y) - cam[1]
    s.blit(_imagen(tipo), (x - OX, y - OY))
    if tipo == "armario":
        # Un frasco por químico: lleno si hay en el estante compartido.
        for i, q in enumerate(q for q in QUIMICOS if q != "mucina"):
            fx, fy = x - 28 + i % 5 * 14, y - 28 + i // 5 * 19
            item_chico(s, q, fx, fy, mesa.estante[q] < 1)
    elif tipo == "mesa":
        # Mortero: la mano da vueltas mientras muele.
        a = t * 11 if en_uso and trabaja else 0.8
        px = x - 27
        pygame.draw.line(s, P.NEGRO, (px + round(math.cos(a) * 5), y - 9), (px, y + 4), 5)
        pygame.draw.line(s, P.HUESO[4], (px + round(math.cos(a) * 5), y - 8), (px, y + 4), 3)
        pygame.draw.polygon(s, P.NEGRO, [(px - 10, y), (px + 10, y), (px + 6, y + 12), (px - 6, y + 12)])
        pygame.draw.polygon(s, P.HUESO[3], [(px - 8, y + 2), (px + 8, y + 2), (px + 5, y + 10), (px - 5, y + 10)])
        if en_uso and trabaja:
            for i in range(4):
                k = (t * 1.8 + i * 0.27) % 1
                s.fill(P.JADE[1 + i % 2], (px + round(math.sin(i * 2.3) * 12 * k), y - 4 - round(k * 14), 2, 2))
        if mesa.listo:
            for i in range(6):
                b = math.tau * i / 6 + t * 2
                s.fill(P.DORADO[1], (x + 1 + round(math.cos(b) * 17), y - 4 + round(math.sin(b) * 13), 2, 2))
            item(s, mesa.encargo, x + 1, y - 4 + round(math.sin(t * 5) * 2))
    elif tipo == "alambique":
        activo = en_uso and trabaja
        cx, cy = x + 12, y - 14
        color = P.JADE[1] if activo else P.CRISTAL[3]
        for dy in range(0, 13):
            medio = int(math.sqrt(max(0, 169 - dy * dy)))
            pygame.draw.line(s, color, (cx - medio + 1, cy + dy), (cx + medio - 1, cy + dy))
        pygame.draw.line(s, P.BLANCO, (cx - 7, cy - 7), (cx - 4, cy - 9), 2)
        for i in range(6 if activo else 2):
            k = (t * (1.6 if activo else 0.4) + i * 0.29) % 1
            pygame.draw.circle(s, P.JADE[3] if activo else P.BLANCO, (cx - 7 + i * 3, cy + 11 - round(k * 11)), 1 + i % 2)
        if activo:
            for i in range(3):
                alto = 5 + round(abs(math.sin(t * 13 + i * 2)) * 5)
                pygame.draw.polygon(s, P.NARANJA, [(cx - 8 + i * 6, y + 6), (cx - 5 + i * 6, y + 6 - alto), (cx - 2 + i * 6, y + 6)])
                k = (t * 0.9 + i * 0.33) % 1
                pygame.draw.circle(s, P.JADE[3], (cx + round(math.sin(t * 3 + i * 2) * 4), y - 42 - round(k * 18)), 4 - round(k * 3))
            s.fill(P.JADE[1], (x - 20, y - 11 + round((t * 2 % 1) * 10), 2, 3))
        pygame.draw.rect(s, color, (x - 22, y, 12, 5))
    elif tipo == "microscopio":
        a = t * (16 if en_uso else 2)
        pygame.draw.line(s, P.NEGRO, (x - 24 - round(math.cos(a) * 5), y - 3), (x - 24 + round(math.cos(a) * 5), y - 3))
        s.fill(P.JADE[1] if en_uso and int(t * 5) % 2 else P.ROSA[1], (x - 22, y + 4, 3, 2))
        s.fill(P.DORADO[2] if en_uso else P.CROMO[0], (x - 3, y + 3, 5, 3))
    elif tipo == "cofre":
        escribir(s, f"Cofre: {vidas} {'vida' if vidas == 1 else 'vidas'}", x, y - 18, P.ROJO if vidas else P.TINTA[1], 1, P.BLANCO)
        for i in range(min(vidas, 3)):
            corazon(s, x - 14 + i * 14, y - 30 + round(math.sin(t * 3 + i) * 2), 1)
    elif tipo == "planta" and en_uso:
        # Gotas de riego.
        for i in range(4):
            k = (t * 1.5 + i * 0.25) % 1
            s.fill(P.CRISTAL[2], (x + 12 - round(k * 9) - i % 2 * 2, y - 14 + round(k * 14), 2, 3))


@lru_cache(maxsize=32)
def _chico(clave: str, apagado: bool) -> pygame.Surface:
    lienzo = pygame.Surface((22, 24), pygame.SRCALPHA)
    item(lienzo, clave, 11, 12, apagado)
    return pygame.transform.scale(lienzo, (13, 14))


def item_chico(s, clave: str, x: int, y: int, apagado: bool = False) -> None:
    s.blit(_chico(clave, apagado), (x - 6, y - 7))
