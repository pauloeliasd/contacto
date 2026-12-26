"""Lágrima, lente, estuches, frasco y objetos del mapa."""

import math
import random
from functools import lru_cache

import pygame

from .. import balance as B
from . import paleta as P

POZO_R = 21


@lru_cache(maxsize=44)
def disco(suciedad: int, r: int = B.LENTE_RADIO) -> pygame.Surface:
    s = pygame.Surface((r * 2 + 3, r * 2 + 3), pygame.SRCALPHA)
    c, t, azar = r + 1, suciedad / 10, random.Random(4)
    for y in range(r * 2 + 3):
        for x in range(r * 2 + 3):
            d = math.hypot(x - c, y - c)
            if d > r + 1.2:
                continue
            sucio = azar.random() < t * 0.9
            if d > r - 0.8:
                color, alfa = P.NEGRO, 255
            elif d > r - 2.6:
                color, alfa = (P.VERDE[4] if t > 0.5 else P.CRISTAL[5]), 255
            else:
                color = P.trama(P.VERDE if sucio else P.CRISTAL, 2.4 + (y - c) / r * 1.6, x, y)
                alfa = 235 if sucio else 205
            s.set_at((x, y), (*color, alfa))
    pygame.draw.rect(s, P.CRISTAL[5], (c - r // 2 - 2, c - r // 2 - 2, 4, 2))
    pygame.draw.rect(s, P.CRISTAL[5], (c - r // 2 - 3, c - r // 2, 2, 3))
    return s


def _suciedad(contaminacion: float) -> int:
    return min(10, math.ceil(contaminacion / B.LENTE_LIMITE * 10))


def _carita(s, x, y, vx, vy, asustado) -> None:
    dx, dy = round(vx / 60), round(vy / 70)
    for lado in (-1, 1):
        ox = x + lado * 4 + dx
        pygame.draw.rect(s, P.NEGRO, (ox - 2, y - 2 + dy, 4, 5))
        s.fill(P.HUESO[5], (ox - 1, y - 2 + dy, 2, 2))
    if asustado:
        pygame.draw.rect(s, P.NEGRO, (x - 1 + dx, y + 5 + dy, 3, 3))
    else:
        pygame.draw.line(s, P.NEGRO, (x - 1 + dx, y + 5 + dy), (x + 1 + dx, y + 5 + dy))


# Cuerpo, luz y brillo de cada jugador.
COLOR_JUGADOR = (
    (P.CRISTAL[2], P.CRISTAL[3], P.CRISTAL[5]), (P.ROSA[1], P.ROSA[2], P.ROSA[3]), (P.JADE[1], P.JADE[2], P.JADE[3]),
    (P.MORADO[1], P.MORADO[2], P.MORADO[3]), (P.DORADO[1], P.DORADO[2], P.DORADO[3]),
)


def caida(s, x, y, t: float, numero: int, queda: float, avance: float) -> None:
    """Gotita sin vida: un charco con cara, el tiempo que le queda y cuánto falta para revivirla."""
    base, luz, brillo = COLOR_JUGADOR[numero]
    pygame.draw.ellipse(s, P.NEGRO, (x - 19, y - 4, 39, 19))
    pygame.draw.ellipse(s, base, (x - 17, y - 2, 35, 15))
    pygame.draw.ellipse(s, luz, (x - 13, y, 27, 10))
    for lado in (-1, 1):
        for d in (-1, 1):
            pygame.draw.line(s, P.NEGRO, (x + lado * 6 - 2, y + 4 - 2 * d), (x + lado * 6 + 2, y + 4 + 2 * d))
    pygame.draw.line(s, P.NEGRO, (x - 2, y + 9), (x + 2, y + 9))
    k = (t * 0.8) % 1
    pygame.draw.circle(s, brillo, (x + 10, y - round(k * 14)), 2)
    r = pygame.Rect(x - 18, y - 19, 36, 5)
    pygame.draw.rect(s, P.NEGRO, r.inflate(2, 2))
    pygame.draw.rect(s, P.BLANCO, r)
    pygame.draw.rect(s, P.JADE[1] if avance else P.ROJO, (r.x, r.y, round(r.w * min(1.0, avance or queda)), r.h))


def jugador(s, x, y, vx, vy, lente, t, visible, asustado, numero: int = 0) -> None:
    base, luz, brillo = COLOR_JUGADOR[numero]
    pygame.draw.ellipse(s, P.SOMBRA, (x - 10, y + 9, 21, 7))
    if not visible:
        return
    v = math.hypot(vx, vy)
    salto = round(abs(math.sin(t * 10)) * 2) if v > 30 else round(math.sin(t * 3))
    y -= salto
    # Lágrima: gota con la punta inclinada contra el movimiento. Lleva el lente en alto.
    punta = (x - round(vx / 24), y - 15 - round(vy / 40))
    if lente:
        for lado in (-1, 1):
            pygame.draw.line(s, P.NEGRO, (x + lado * 7, y), (x + lado * 9, y - 13), 5)
            pygame.draw.line(s, base, (x + lado * 7, y), (x + lado * 9, y - 13), 2)
        punta = (x, y - 9)
    for extra, color in ((2, P.NEGRO), (0, base)):
        pygame.draw.polygon(s, color, [(punta[0], punta[1] - extra * 2), (x - 8 - extra, y), (x + 8 + extra, y)])
        pygame.draw.circle(s, color, (x, y + 2), 9 + extra)
    pygame.draw.circle(s, luz, (x - 1, y + 1), 7)
    s.fill(brillo, (x - 6, y - 4, 3, 2))
    if lente:
        # El lente se estira en la dirección en que se mueve, como algo blando.
        img = disco(_suciedad(lente.contaminacion))
        ex, ey = min(0.22, abs(vx) / 900), min(0.22, abs(vy) / 900)
        ancho, alto = round(img.get_width() * (1 + ex - ey * 0.6)), round(img.get_height() * (1 + ey - ex * 0.6))
        s.blit(pygame.transform.scale(img, (ancho, alto)), (x - ancho // 2 - round(vx / 60), y - 23 - alto // 2))
    _carita(s, x, y, vx, vy, asustado)


_CORAZON = (".XX...XX.", "XooX.XooX", "XwoooooaX", "XwoooooaX", ".XoooooX.", "..XoaaX..", "...XaX...", "....X....")


def corazon(s, x, y, escala: int = 2, lleno: bool = True) -> None:
    """Vida. (x, y) es el centro."""
    colores = {"X": P.NEGRO, "o": P.ROSA[1], "a": P.ROSA[0], "w": P.ROSA[3]} if lleno else {"X": P.CROMO[1], **dict.fromkeys("oaw", P.LOZA[2])}
    for f, fila in enumerate(_CORAZON):
        for c, letra in enumerate(fila):
            if letra != ".":
                s.fill(colores[letra], (x + c * escala - 9 * escala // 2, y + (f - 4) * escala, escala, escala))


# Forma y color de cada químico. Los medicamentos son goteros con el color de lo que curan.
_QUIMICOS = {
    "phmb": ("matraz", (58, 150, 214)), "borico": ("frasco", (236, 240, 246)), "sal": ("frasco", (250, 214, 226)),
    "edta": ("tubo", (246, 166, 52)), "benzalconio": ("matraz", (150, 96, 206)), "ciprofloxacino": ("tubo", (226, 62, 84)),
    "polimixina": ("frasco", (120, 204, 150)), "ganciclovir": ("matraz", (52, 84, 190)),
    "natamicina": ("matraz", (236, 208, 70)), "clorhexidina": ("tubo", (236, 104, 178)),
    "mucina": ("gel", P.ROSA[2]),
}
_MEDICAMENTOS = {"solucion": P.CRISTAL[2], "conjuntival": (84, 186, 120), "antibiotico": (226, 62, 84), "antiviral": (52, 84, 190), "antifungico": (222, 186, 40), "antiamebiano": (150, 96, 206)}


@lru_cache(maxsize=64)
def _item(clave: str, apagado: bool) -> pygame.Surface:
    s = pygame.Surface((22, 24), pygame.SRCALPHA)
    if clave == "vida":
        corazon(s, 11, 13)
    elif clave == "mucina":
        # Grumo de gel rosado.
        for extra, color in ((2, P.NEGRO), (0, P.ROSA[2])):
            for x, y, r in ((8, 15, 5), (14, 14, 5), (11, 9, 5)):
                pygame.draw.circle(s, color, (x, y), r + extra)
        pygame.draw.circle(s, P.ROSA[1], (13, 16), 2)
        s.fill(P.BLANCO, (8, 8, 3, 2))
    elif clave.removesuffix("_f") in _MEDICAMENTOS:
        color = _MEDICAMENTOS[clave.removesuffix("_f")]
        pygame.draw.rect(s, P.NEGRO, (4, 9, 15, 15), border_radius=4)
        pygame.draw.rect(s, color, (6, 11, 11, 11), border_radius=2)
        pygame.draw.polygon(s, P.NEGRO, [(7, 9), (10, 1), (12, 1), (15, 9)])
        pygame.draw.polygon(s, P.BLANCO, [(9, 8), (11, 3), (13, 8)])
        s.fill(P.BLANCO, (10, 13, 3, 7))
        s.fill(P.BLANCO, (8, 15, 7, 3))
        if clave.endswith("_f"):
            # Versión fuerte: tapa y borde dorados.
            pygame.draw.polygon(s, P.DORADO[1], [(9, 8), (11, 3), (13, 8)])
            pygame.draw.rect(s, P.DORADO[2], (5, 10, 13, 13), 1, border_radius=3)
    else:
        forma, color = _QUIMICOS[clave]
        claro = tuple(min(255, c + 60) for c in color)
        if forma == "matraz":
            pygame.draw.polygon(s, P.NEGRO, [(8, 2), (13, 2), (13, 9), (20, 21), (18, 23), (3, 23), (1, 21), (8, 9)])
            pygame.draw.polygon(s, P.CRISTAL[4], [(10, 4), (11, 4), (11, 10), (17, 21), (4, 21), (10, 10)])
            pygame.draw.polygon(s, color, [(8, 14), (13, 14), (17, 21), (4, 21)])
            pygame.draw.line(s, claro, (8, 14), (13, 14))
            pygame.draw.rect(s, P.NEGRO, (6, 1, 9, 3))
        elif forma == "tubo":
            pygame.draw.rect(s, P.NEGRO, (6, 1, 10, 23), border_radius=5)
            pygame.draw.rect(s, P.CRISTAL[4], (8, 3, 6, 19), border_radius=3)
            pygame.draw.rect(s, color, (8, 9, 6, 13), border_radius=3)
            pygame.draw.line(s, claro, (8, 9), (13, 9))
            pygame.draw.rect(s, P.NEGRO, (4, 0, 14, 4), border_radius=2)
        else:
            pygame.draw.rect(s, P.NEGRO, (2, 6, 18, 18), border_radius=4)
            pygame.draw.rect(s, color, (4, 8, 14, 14), border_radius=3)
            pygame.draw.rect(s, P.BLANCO, (5, 12, 12, 6))
            pygame.draw.line(s, P.TINTA[1], (7, 15), (14, 15))
            pygame.draw.rect(s, P.NEGRO, (4, 1, 14, 7), border_radius=2)
            pygame.draw.rect(s, {"borico": P.AZUL, "polimixina": P.JADE[0]}.get(clave, P.ROSA[1]), (6, 3, 10, 3))
    if clave not in ("vida", "mucina"):
        s.fill(P.BLANCO, (8, 12, 1, 4))
    if apagado:
        s.fill((255, 255, 255, 80), special_flags=pygame.BLEND_RGBA_MULT)
    return s


def item(s, clave: str, x: int, y: int, apagado: bool = False) -> None:
    """Químico o medicamento. (x, y) es el centro."""
    s.blit(_item(clave, apagado), (x - 11, y - 12))


def objeto(s, tipo: str, x, y, t: float) -> None:
    """Algo del mapa: flota y brilla para distinguirse de los obstáculos."""
    sube = round(math.sin(t * 4 + x) * 2)
    pygame.draw.ellipse(s, P.SOMBRA, (x - 9, y + 9, 19, 6))
    for i in range(6):
        a = math.tau * i / 6 + t * 1.6
        s.fill(P.ROSA[1] if tipo in ("vida", "mucina") else P.JADE[1], (x + round(math.cos(a) * 19), y + round(math.sin(a) * 14), 2, 2))
    item(s, tipo, x, y - 2 + sube)


def bala(s, x: int, y: int, vx: float, vy: float, numero: int) -> None:
    """Gotita disparada, con su estela."""
    base, luz, brillo = COLOR_JUGADOR[numero]
    v = math.hypot(vx, vy) or 1
    cola = (x - round(vx / v * 11), y - round(vy / v * 11))
    pygame.draw.line(s, P.NEGRO, cola, (x, y), 5)
    pygame.draw.circle(s, P.NEGRO, (x, y), 5)
    pygame.draw.line(s, luz, cola, (x, y), 2)
    pygame.draw.circle(s, base, (x, y), 3)
    s.fill(brillo, (x - 1, y - 2, 2, 2))


def mira(s, x: int, y: int, lista: bool) -> None:
    """Hacia dónde se dispara. Se abre mientras recarga."""
    d = 5 if lista else 8
    for ancho, color in ((3, P.BLANCO), (1, P.ROJO)):
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            pygame.draw.line(s, color, (x + dx * d, y + dy * d), (x + dx * (d + 5), y + dy * (d + 5)), ancho)
    s.fill(P.ROJO, (x, y, 1, 1))


@lru_cache(maxsize=101)
def pozo(contaminacion: int) -> pygame.Surface:
    """Compartimento: aro cromado que se cubre de moho y baba al contaminarse."""
    r = POZO_R + 4
    s = pygame.Surface((r * 2 + 1, r * 2 + 11), pygame.SRCALPHA)
    t = contaminacion / 100
    for y in range(r * 2 + 1):
        for x in range(r * 2 + 1):
            d = math.hypot(x - r, y - r)
            if d > r + 0.3:
                continue
            if d > r - 1 or POZO_R - 1.2 < d <= POZO_R:
                color = P.NEGRO
            elif d > POZO_R:
                color = P.trama(P.CROMO, 3.2 - (y - r) / 12, x, y)
            else:
                color = P.trama(P.VERDE if t >= 0.3 else P.CELESTE, 1.6 + (y - r) / 14 + t, x, y)
            s.set_at((x, y), color)
    azar = random.Random(12)
    for i in range(60):
        a, d = azar.uniform(0, math.tau), azar.uniform(POZO_R - 6, r)
        tam, largo = azar.randint(1, 3), azar.randint(3, 9)
        if i >= contaminacion * 0.6:
            break
        x, y = round(r + math.cos(a) * d), round(r + math.sin(a) * d)
        pygame.draw.circle(s, P.VERDE[2 + i % 3], (x, y), tam)
        if i % 5 == 0 and y > r:
            pygame.draw.line(s, P.VERDE[3], (x, y), (x, y + largo), 2)
    return s


def estuche(s, izquierda, derecha, y, persona, t) -> None:
    """Dibuja el par de pozos con sus lentes. Las posiciones son los centros."""
    pygame.draw.rect(s, P.NEGRO, (izquierda, y - 7, derecha - izquierda, 14))
    pygame.draw.rect(s, P.CROMO[2], (izquierda, y - 5, derecha - izquierda, 10))
    img = pozo(int(persona.contaminacion))
    for lado, x in (("izquierdo", izquierda), ("derecho", derecha)):
        s.blit(img, (x - POZO_R - 4, y - POZO_R - 4))
        lente = persona.estuche[lado].lente
        if lente:
            s.blit(disco(_suciedad(lente.contaminacion), 14), (x - 15, y - 15))
        for i in range(int(persona.contaminacion // 20)):
            k = (t * (0.4 + persona.contaminacion / 120) + i * 0.37) % 1
            pygame.draw.circle(s, P.VERDE[5], (x + round(math.sin(i * 2.4) * 11), y + 10 - round(k * 22)), 1 + i % 2, 1)


def frasco(s, x, y, lleno: float, t: float, escala: int = 1) -> None:
    """Frasco de solución: `lleno` va de 0 a 1. (x, y) es el centro de la base."""
    w, h = 26 * escala, 40 * escala
    cuerpo = pygame.Rect(x - w // 2, y - h, w, h)
    cuello = pygame.Rect(x - w // 4, y - h - 8 * escala, w // 2, 9 * escala)
    for r in (cuerpo, cuello):
        pygame.draw.rect(s, P.NEGRO, r.inflate(4, 4), border_radius=4 * escala)
    pygame.draw.rect(s, P.HUESO[4], cuello)
    pygame.draw.rect(s, P.HUESO[4], cuerpo, border_radius=3 * escala)
    alto = round((h - 4) * max(0.0, min(1.0, lleno)))
    if alto > 1:
        liquido = pygame.Rect(cuerpo.x + 2, cuerpo.bottom - 2 - alto, w - 4, alto)
        pygame.draw.rect(s, P.CRISTAL[2], liquido, border_radius=2 * escala)
        for i in range(w - 4):
            s.set_at((liquido.x + i, liquido.y + round(math.sin(t * 4 + i * 0.4))), P.CRISTAL[4])
        for i in range(3 * escala):
            k = (t * 0.5 + i * 0.31) % 1
            if k * alto > 4:
                s.set_at((liquido.x + (i * 7) % (w - 6) + 1, liquido.bottom - round(k * alto)), P.CRISTAL[5])
    pygame.draw.rect(s, P.AZUL, (cuello.x - 2, cuello.y - 5 * escala, cuello.w + 4, 6 * escala))
    pygame.draw.rect(s, P.NEGRO, (cuello.x - 2, cuello.y - 5 * escala, cuello.w + 4, 6 * escala), 1)
    pygame.draw.line(s, P.CRISTAL[5], (cuerpo.x + 3, cuerpo.y + 5), (cuerpo.x + 3, cuerpo.y + h // 2), escala)
