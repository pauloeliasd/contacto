"""Bacterias de contorno grueso, tonos planos y brillo húmedo. Dibujos originales."""

import math
from typing import NamedTuple

import pygame

from .. import balance as B
from . import paleta as P
from .fuente import escribir

BORDE = 2


def bolas(s, puntos: list[tuple[float, float, float]], tono: list) -> None:
    """Varias bolas fundidas en una sola silueta: primero todos los contornos y luego los rellenos."""
    for x, y, r in puntos:
        pygame.draw.circle(s, P.NEGRO, (round(x), round(y)), round(r) + BORDE)
    for x, y, r in puntos:
        x, y, r = round(x), round(y), round(r)
        pygame.draw.circle(s, tono[0], (x, y), r)
        pygame.draw.circle(s, tono[1], (x - 1, y - 1), r - 1)
        if r >= 5:
            pygame.draw.circle(s, tono[2], (x - r // 4, y - r // 4), r * 5 // 9)
            pygame.draw.rect(s, tono[3], (x - r // 2 - 1, y - r // 2 - 1, 3, 2))


def ojo(s, x, y, r, mirada, enojo=0) -> None:
    """Ojo blanco con pupila. `enojo` inclina la ceja: 1 o -1 según el lado."""
    x, y = round(x), round(y)
    pygame.draw.circle(s, P.NEGRO, (x, y), r + 1)
    pygame.draw.circle(s, P.HUESO[5], (x, y), r)
    px, py = x + round(math.cos(mirada) * r * 0.45), y + round(math.sin(mirada) * r * 0.45)
    pygame.draw.rect(s, P.NEGRO, (px - 1, py - 1, 3 if r > 3 else 2, 3 if r > 3 else 2))
    if enojo:
        pygame.draw.line(s, P.NEGRO, (x - r - 1, y - r + (0 if enojo > 0 else 3) - 1), (x + r + 1, y - r + (3 if enojo > 0 else 0) - 1), 2)


def boca(s, x, y, ancho, alto) -> None:
    """Boca abierta con dientes desparejos."""
    x, y = round(x), round(y)
    pygame.draw.ellipse(s, P.NEGRO, (x - ancho // 2, y - alto // 2, ancho, alto))
    for i, dx in enumerate(range(-ancho // 2 + 2, ancho // 2 - 2, 4)):
        pygame.draw.rect(s, P.HUESO[5], (x + dx, y - alto // 2 + 1, 2, 2 + i % 2))


def _estreptococo(s, e, x, y, t, mirada, cam) -> None:
    cuentas = [(cx - cam[0], cy - cam[1]) for cx, cy in e.cuerpo]
    puntos = [
        (cx, cy + math.sin(t * 8 - i) * 1.2, 7.6 - i * 0.5) for i, (cx, cy) in reversed(list(enumerate(cuentas)))
    ]
    if e.estado == "tensa":
        # Se encoge y tiembla antes de lanzarse.
        x += round(math.sin(t * 60) * 2)
        pygame.draw.circle(s, P.ROJO, (x, y), 13 + round(12 * max(0.0, e.reloj) / B.LATIGO_AVISO), 2)
    bolas(s, puntos + [(x, y, 10)], P.ROSA)
    for lado in (-1, 1):
        ojo(s, x + lado * 4, y - 2, 3, mirada, lado if e.alerta else 0)
    boca(s, x, y + 5, 9, 5 if e.alerta else 3)


def _estafilococo(s, e, x, y, t, mirada, cam) -> None:
    hincha = 1 - e.reloj / B.RACIMO_AVISO if e.estado == "hincha" else 0.0
    k = 1 + 0.05 * math.sin(t * 5) + hincha * 0.35
    temblor = round(math.sin(t * 60)) if hincha else 0
    puntos = []
    for i in range(7):
        a = math.tau * i / 7 + 0.15 * math.sin(t * 2)
        puntos.append((x + math.cos(a) * 11 * k + temblor, y + math.sin(a) * 9 * k, 6.5 * k))
    bolas(s, puntos + [(x + temblor, y, 9.5 * k)], P.DORADO)
    ojo(s, x - 5, y - 2, 4, mirada, 1 if e.alerta else 0)
    ojo(s, x + 5, y - 3, 3, mirada, -1 if e.alerta else 0)
    boca(s, x, y + 6, 12, 7 if hincha else 4)


def _helicobacter(s, e, x, y, t, mirada, cam) -> None:
    ux, uy = math.cos(e.rumbo), math.sin(e.rumbo)
    ritmo = {"embiste": 34, "apunta": 22, "aturdido": 2}.get(e.estado, 7)
    onda = 2 if e.estado == "embiste" else 5
    if e.estado == "apunta":
        x += math.sin(t * 70) * 1.5
        # Línea de aviso hacia donde va a embestir.
        for d in range(26, 150, 10):
            pygame.draw.rect(s, P.ROJO, (x + ux * d, y + uy * d, 2, 2))
    # Flagelos ondulantes en la cola.
    for k in (-1, 0, 1):
        previo = None
        for i in range(8):
            d = -20 - i * 3
            lado = k * (2 + i) + math.sin(t * ritmo + i * 0.9 + k) * 3
            punto = (x + ux * d - uy * lado, y + uy * d + ux * lado)
            if previo:
                pygame.draw.line(s, P.NEGRO, previo, punto, 3)
                pygame.draw.line(s, P.JADE[1], previo, punto, 1)
            previo = punto
    puntos = []
    for i in range(6):
        d, lado = i * 6 - 20, math.sin(t * ritmo - i * 1.3) * onda
        puntos.append((x + ux * d - uy * lado, y + uy * d + ux * lado, 6 + i * 0.4))
    cx, cy = x + ux * 13, y + uy * 13
    bolas(s, puntos + [(cx, cy, 9)], P.JADE)
    if e.estado == "aturdido":
        for lado in (-1, 1):
            pygame.draw.line(s, P.NEGRO, (cx + lado * 4 - 2, cy - 4), (cx + lado * 4 + 2, cy), 1)
            pygame.draw.line(s, P.NEGRO, (cx + lado * 4 + 2, cy - 4), (cx + lado * 4 - 2, cy), 1)
        boca(s, cx, cy + 5, 6, 3)
        return
    for lado in (-1, 1):
        ojo(s, cx + lado * 4, cy - 2, 3, mirada, lado)
    boca(s, cx, cy + 5, 9, 5)


def _agregatibacter(s, e, x, y, t, mirada, cam) -> None:
    carga = 1 - e.reloj / B.ESCUPE_AVISO if e.estado == "carga" else 0.0
    # Bacilos cortos amontonados: cada uno son dos bolas unidas.
    puntos = []
    for i, (dx, dy, a) in enumerate(((-10, 5, 0.5), (10, 6, -0.6), (-9, -7, -0.7), (9, -7, 0.8), (0, 9, 0))):
        a += 0.2 * math.sin(t * 3 + i)
        for lado in (-1, 1):
            puntos.append((x + dx + math.cos(a) * 4 * lado, y + dy + math.sin(a) * 4 * lado, 5.5))
    bolas(s, puntos + [(x, y - carga * 3, 11 + carga * 2)], P.MORADO)
    # Un ojo grande, otro chico y una boca que se abre para escupir.
    ojo(s, x - 4, y - 5 - carga * 3, 4, mirada, 1 if e.alerta else 0)
    ojo(s, x + 5, y - 6 - carga * 3, 2, mirada)
    boca(s, x, y + 4, 10 + round(carga * 4), 5 + round(carga * 6))
    if carga:
        pygame.draw.circle(s, P.VERDE[5], (round(x), round(y + 5)), round(1 + carga * 3))


def _bacteriofago(s, e, x, y, t, mirada, cam) -> None:
    agacha = 5 if e.estado == "agacha" else 0
    aire = e.estado == "salta"
    base = y + 9
    cabeza = y - 14 + agacha + (0 if aire else math.sin(t * 4))
    # Seis patas articuladas.
    for lado in (-1, 1):
        for i, abre in enumerate((8, 14, 19)):
            rodilla = (x + lado * (abre * 0.65 + agacha), base - 11 + i * 2 + agacha)
            pie = (x + lado * (abre * (0.6 if aire else 1)), base + (6 if aire else 2) - i)
            for grosor, color in ((5, P.NEGRO), (2, P.ACERO[2])):
                pygame.draw.line(s, color, (x, base - 5), rodilla, grosor)
                pygame.draw.line(s, color, rodilla, pie, grosor)
    # Vaina con anillos.
    alto = max(6, round(base - 4 - cabeza - 8))
    pygame.draw.rect(s, P.NEGRO, (x - 5, cabeza + 8, 10, alto))
    for i in range(0, alto - 1, 3):
        pygame.draw.rect(s, P.ACERO[1 + i // 3 % 2], (x - 3, cabeza + 8 + i, 6, 2))
    # Cabeza icosaédrica: hexágono con facetas.
    def hexagono(r):
        return [(x + math.sin(math.tau * i / 6) * r, cabeza - math.cos(math.tau * i / 6) * r * 1.1) for i in range(6)]

    pygame.draw.polygon(s, P.NEGRO, hexagono(15))
    v = hexagono(12)
    pygame.draw.polygon(s, P.ACERO[1], v)
    pygame.draw.polygon(s, P.ACERO[2], [v[0], v[5], v[4], (x, cabeza)])
    pygame.draw.polygon(s, P.ACERO[0], [v[2], v[3], (x, cabeza)])
    pygame.draw.rect(s, P.ACERO[3], (x - 7, cabeza - 7, 3, 2))
    ojo(s, x, cabeza, 5, mirada, 1 if e.alerta else 0)


def _corona(s, x, y) -> None:
    """Todos los jefes la llevan: se reconocen sin depender del color."""
    x, y = round(x), round(y)
    pygame.draw.polygon(s, P.NEGRO, [(x - 11, y + 4), (x - 12, y - 9), (x - 5, y - 4), (x, y - 12), (x + 5, y - 4), (x + 12, y - 9), (x + 11, y + 4)])
    pygame.draw.polygon(s, P.DORADO[2], [(x - 8, y + 1), (x - 9, y - 4), (x - 5, y - 1), (x, y - 8), (x + 5, y - 1), (x + 9, y - 4), (x + 8, y + 1)])


def _serpiente(s, e, x, y, t, mirada, cam) -> None:
    n = len(e.cuerpo)
    puntos = [
        (cx - cam[0], cy - cam[1] + math.sin(t * 7 - i * 0.8) * 1.2, 12 - i * 6 / max(1, n))
        for i, (cx, cy) in reversed(list(enumerate(e.cuerpo)))
    ]
    bolas(s, puntos + [(x, y, 17)], P.ROSA)
    for lado in (-1, 1):
        ojo(s, x + lado * 7, y - 3, 5, mirada, lado)
    boca(s, x, y + 8, 17, 9)
    _corona(s, x, y - 17)


def _ameba(s, e, x, y, t, mirada, cam) -> None:
    if e.estado == "quiste":
        # Quiste: cáscara gruesa de doble pared, con los ojos cerrados. No hace daño.
        tiembla = round(math.sin(t * 50)) if e.reloj < 0.5 else 0
        x += tiembla
        caras = [(x + math.cos(math.tau * i / 7 + 0.3) * 17, y + math.sin(math.tau * i / 7 + 0.3) * 16) for i in range(7)]
        pygame.draw.polygon(s, P.NEGRO, [(x + (a - x) * 1.16, y + (b - y) * 1.16) for a, b in caras])
        pygame.draw.polygon(s, P.HUESO[2], caras)
        pygame.draw.circle(s, P.HUESO[1], (x, y), 12)
        pygame.draw.circle(s, P.HUESO[3], (x - 1, y - 1), 11)
        for lado in (-1, 1):
            pygame.draw.line(s, P.NEGRO, (x + lado * 5 - 2, y - 1), (x + lado * 5 + 2, y - 1), 2)
        return
    # Cuerpo blando con seudópodos que se alargan, y espinas finas.
    puntos = []
    for i in range(8):
        a = math.tau * i / 8 + 0.2 * math.sin(t * 1.7)
        d = 14 + 5 * math.sin(t * 5 + i * 2.1)
        px, py = x + math.cos(a) * d, y + math.sin(a) * d
        pygame.draw.line(s, P.NEGRO, (px, py), (px + math.cos(a) * 12, py + math.sin(a) * 12), 2)
        puntos.append((px, py, 7))
    bolas(s, puntos + [(x, y, 16)], P.MORADO)
    ojo(s, x, y - 3, 8, mirada, 1)
    boca(s, x, y + 10, 14, 6)
    _corona(s, x, y - 20)


def _superfago(s, e, x, y, t, mirada, cam) -> None:
    # El bacteriófago al doble de tamaño, sin suavizar.
    lienzo = pygame.Surface((64, 60), pygame.SRCALPHA)
    copia = Pose({"agacha": "agacha", "salta": "salta"}.get(e.estado, "normal"), True)
    _bacteriofago(lienzo, copia, 32, 36, t, mirada, cam)
    s.blit(pygame.transform.scale2x(lienzo), (x - 64, y - 82))
    _corona(s, x, y - 70 + (10 if e.estado == "agacha" else 0))


class Pose(NamedTuple):
    estado: str
    alerta: bool


def onda(s, o, cam) -> None:
    """Anillo por tramos: donde un obstáculo lo corta, se ve cortado."""
    n = len(o.alcances)
    for grosor, color in ((B.ONDA_GROSOR + 4, P.NEGRO), (B.ONDA_GROSOR, P.ROJO), (3, P.ROSA[3])):
        for i, alcance in enumerate(o.alcances):
            if o.r < alcance:
                a, b = math.tau * i / n, math.tau * (i + 1) / n
                pygame.draw.line(
                    s, color,
                    (o.x - cam[0] + math.cos(a) * o.r, o.y - cam[1] + math.sin(a) * o.r),
                    (o.x - cam[0] + math.cos(b) * o.r, o.y - cam[1] + math.sin(b) * o.r), grosor,
                )


DIBUJOS = {
    "serpiente": _serpiente,
    "ameba": _ameba,
    "superfago": _superfago,
    "estreptococo": _estreptococo,
    "estafilococo": _estafilococo,
    "helicobacter": _helicobacter,
    "agregatibacter": _agregatibacter,
    "bacteriofago": _bacteriofago,
}


def sombra(s, x, y, r) -> None:
    pygame.draw.ellipse(s, P.SOMBRA, (x - r, y - r // 3, r * 2, max(3, r * 2 // 3)))


def dibujar(s, e, cam, t: float, jugador) -> None:
    x, y = round(e.x - cam[0]), round(e.y - cam[1])
    r = round(B.DEFS[e.tipo].radio)
    if e.estado == "aviso":
        k = 1 - e.reloj / B.AVISO
        pygame.draw.ellipse(s, P.SOMBRA, (x - r * k, y - r * k / 2, r * 2 * k, r * k))
        escribir(s, "!", x, y - 14, P.OLIVA, 2, P.BLANCO)
        return
    if e.estado in ("agacha", "salta"):
        # La marca muestra dónde va a caer.
        dx, dy = round(e.destino[0] - cam[0]), round(e.destino[1] - cam[1])
        ancho = 34 if e.tipo in B.JEFES else 17
        for i in range(ancho - 3):
            a = math.tau * i / (ancho - 3) + t * 3
            pygame.draw.rect(s, P.ROJO, (dx + math.cos(a) * ancho, dy + math.sin(a) * ancho * 0.65, 2, 2))
        if e.estado == "salta":
            sombra(s, x, y + 6, 10)
    mirada = math.atan2(jugador[1] - e.y, jugador[0] - e.x) if e.alerta else e.rumbo
    if e.altura == 0 and e.tipo not in ("bacteriofago", "superfago"):
        sombra(s, x, y + r, r)
    DIBUJOS[e.tipo](s, e, x, round(y - e.altura), t, mirada, cam)


def gota(s, g, cam) -> None:
    x, y = round(g.x - cam[0]), round(g.y - cam[1])
    if g.tipo == "aguja":
        a = math.atan2(g.vy, g.vx)
        punta = (x + math.cos(a) * 6, y + math.sin(a) * 6)
        cola = (x - math.cos(a) * 6, y - math.sin(a) * 6)
        pygame.draw.line(s, P.NEGRO, cola, punta, 5)
        pygame.draw.line(s, P.ACERO[3], cola, punta, 2)
        return
    bolas(s, [(x, y, B.GOTA_RADIO + 1)], P.DORADO)
    s.fill(P.DORADO[3], (x - 2, y - 2, 2, 2))


def escupitajo(s, g, cam) -> None:
    x = g.origen[0] + (g.destino[0] - g.origen[0]) * g.t - cam[0]
    y = g.origen[1] + (g.destino[1] - g.origen[1]) * g.t - cam[1]
    dx, dy = round(g.destino[0] - cam[0]), round(g.destino[1] - cam[1])
    r = B.CHARCO_RADIO
    pygame.draw.ellipse(s, P.ROJO, (dx - r, dy - r * 0.7, r * 2, r * 1.4), 1)
    sombra(s, round(x), round(y), 5)
    bolas(s, [(x, y - math.sin(math.pi * g.t) * 46, 6)], [P.VERDE[2], P.VERDE[3], P.VERDE[4], P.VERDE[5]])


def charco(s, c, cam, t) -> None:
    x, y = round(c.x - cam[0]), round(c.y - cam[1])
    r = B.CHARCO_RADIO * min(1.0, c.vida * 1.5, (B.CHARCO_VIDA - c.vida) * 6 + 0.3)
    manchas = [(0, 0, 0.75)] + [(math.cos(i * 1.26) * 0.55, math.sin(i * 1.26) * 0.4, 0.42) for i in range(5)]
    for extra, color in ((2, P.NEGRO), (0, P.VERDE[2]), (-3, P.VERDE[3])):
        for mx, my, mr in manchas:
            ancho = r * mr + extra
            if ancho > 0:
                pygame.draw.ellipse(s, color, (x + mx * r - ancho, y + my * r - ancho * 0.7, ancho * 2, ancho * 1.4))
    for i in range(3):
        k = (t * 0.8 + i / 3) % 1
        pygame.draw.circle(s, P.VERDE[5], (x + round(math.sin(i * 2.5) * r * 0.5), y + i * 4 - 5), 1 + round(k * 2), 1)
