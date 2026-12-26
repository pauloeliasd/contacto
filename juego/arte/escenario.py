"""El baño visto desde arriba: pisos de baldosa, muros de azulejo, espejos, lavamanos y objetos."""

import math
import random
from functools import lru_cache

import pygame

from .. import balance as B
from ..nucleo.mapa import ALTO, ANCHO, COLUMNAS, FILAS, SALAS, T, Mapa, Monumento
from . import paleta as P
from . import laboratorio, sintomas
from .caras import imagen
from .fuente import escribir

# Dos tonos de baldosa y el de la junta.
SUELOS = {
    "blanco": ((250, 253, 255), (236, 245, 251), (200, 220, 234)),
    "celeste": ((246, 251, 254), (196, 227, 245), (168, 205, 228)),
    "agua": ((226, 245, 249), (188, 226, 236), (154, 203, 218)),
    "lila": ((250, 247, 254), (222, 212, 242), (192, 180, 220)),
    "menta": ((242, 252, 246), (202, 235, 216), (166, 208, 184)),
    "laboratorio": ((240, 250, 232), (208, 234, 190), (164, 200, 146)),
}
MARCO = 7


def _baldosa(tema: str, azar: random.Random) -> pygame.Surface:
    """Cuatro baldosas en damero, con canto iluminado y algún brillo o gota de agua."""
    s = pygame.Surface((T, T))
    claro, oscuro, junta = SUELOS[tema]
    s.fill(junta)
    m = T // 2
    for i in range(2):
        for j in range(2):
            color = claro if (i + j) % 2 == 0 else oscuro
            r = pygame.Rect(i * m + 1, j * m + 1, m - 1, m - 1)
            pygame.draw.rect(s, color, r)
            pygame.draw.line(s, P.BLANCO, r.topleft, (r.right - 1, r.top))
            pygame.draw.line(s, P.BLANCO, r.topleft, (r.left, r.bottom - 1))
            if azar.random() < 0.16:
                x, y = r.x + azar.randint(3, 6), r.y + azar.randint(7, 11)
                for k in range(azar.randint(3, 6)):
                    s.set_at((x + k, y - k), P.BLANCO)
                    s.set_at((x + k + 2, y - k), P.BLANCO)
    if azar.random() < 0.14:
        x, y = azar.randint(8, 24), azar.randint(8, 24)
        pygame.draw.ellipse(s, P.CELESTE[1], (x - 4, y - 2, 9, 6))
        pygame.draw.ellipse(s, P.CELESTE[2], (x - 3, y - 2, 7, 4))
        s.set_at((x - 2, y - 1), P.BLANCO)
    return s


def _cara_muro(azar: random.Random) -> pygame.Surface:
    """Muro de frente: moldura blanca, azulejos esmaltados y zócalo."""
    s = pygame.Surface((T, T))
    s.fill(P.AZULEJO[1])
    for f in range(3):
        for c in range(-1, 4):
            r = pygame.Rect(c * 11 + (5 if f % 2 else 0), 6 + f * 8, 10, 7)
            pygame.draw.rect(s, P.AZULEJO[azar.choice((2, 2, 3))], r)
            pygame.draw.line(s, P.AZULEJO[4], r.topleft, (r.right - 1, r.top))
            s.set_at((r.x + 1, r.y + 1), P.BLANCO)
    pygame.draw.rect(s, P.BLANCO, (0, 0, T, 5))
    pygame.draw.line(s, P.CROMO[1], (0, 5), (T, 5))
    pygame.draw.rect(s, P.BLANCO, (0, T - 4, T, 3))
    pygame.draw.line(s, P.CROMO[1], (0, T - 1), (T, T - 1))
    return s


# --- Objetos que hacen de obstáculo ---

def _base() -> pygame.Surface:
    s = pygame.Surface((T, T), pygame.SRCALPHA)
    pygame.draw.ellipse(s, (*P.SOMBRA, 200), (1, 18, 31, 14))
    return s


def _papel() -> pygame.Surface:
    s = _base()
    pygame.draw.rect(s, P.NEGRO, (4, 8, 24, 20), border_radius=4)
    pygame.draw.ellipse(s, P.NEGRO, (4, 2, 24, 14))
    pygame.draw.rect(s, P.LOZA[3], (6, 9, 20, 17), border_radius=3)
    pygame.draw.rect(s, P.LOZA[2], (19, 10, 7, 15), border_radius=3)
    pygame.draw.ellipse(s, P.BLANCO, (6, 4, 20, 10))
    pygame.draw.ellipse(s, P.NEGRO, (11, 6, 10, 6))
    pygame.draw.ellipse(s, P.LOZA[0], (12, 7, 8, 4))
    pygame.draw.line(s, P.LOZA[1], (8, 18), (17, 18))
    return s


def _jabon() -> pygame.Surface:
    s = _base()
    pygame.draw.rect(s, P.NEGRO, (2, 9, 28, 18), border_radius=8)
    pygame.draw.rect(s, P.CELESTE[0], (4, 11, 24, 14), border_radius=6)
    pygame.draw.rect(s, P.CELESTE[1], (4, 11, 24, 10), border_radius=6)
    pygame.draw.rect(s, P.CELESTE[2], (8, 13, 15, 5), border_radius=2)
    for x, y, r in ((7, 7, 4), (14, 5, 3), (24, 8, 4)):
        pygame.draw.circle(s, P.NEGRO, (x, y), r + 1)
        pygame.draw.circle(s, P.CELESTE[3], (x, y), r)
        s.set_at((x - 1, y - 2), P.BLANCO)
    return s


def _toallas() -> pygame.Surface:
    s = _base()
    for i, (color, luz) in enumerate(((P.CELESTE[0], P.CELESTE[1]), (P.LOZA[3], P.BLANCO), (P.CELESTE[1], P.CELESTE[2]))):
        r = pygame.Rect(3, 20 - i * 7, 26, 9)
        pygame.draw.rect(s, P.NEGRO, r, border_radius=4)
        pygame.draw.rect(s, color, r.inflate(-3, -3), border_radius=3)
        pygame.draw.line(s, luz, (r.x + 4, r.y + 2), (r.right - 6, r.y + 2), 2)
    return s


def _balde() -> pygame.Surface:
    s = _base()
    pygame.draw.polygon(s, P.NEGRO, [(3, 8), (29, 8), (25, 29), (7, 29)])
    pygame.draw.polygon(s, P.AZULEJO[0], [(6, 10), (26, 10), (23, 27), (9, 27)])
    pygame.draw.polygon(s, P.AZULEJO[2], [(7, 11), (13, 11), (13, 26), (10, 26)])
    pygame.draw.ellipse(s, P.NEGRO, (2, 3, 28, 12))
    pygame.draw.ellipse(s, P.CROMO[3], (4, 5, 24, 8))
    pygame.draw.ellipse(s, P.CELESTE[1], (6, 6, 20, 6))
    pygame.draw.line(s, P.BLANCO, (10, 8), (16, 8))
    return s


# --- Monumentos ---

def _espejo(s: pygame.Surface, m: Monumento) -> None:
    """Espejo de baño vacío, con marco cromado y repisa. La persona se dibuja encima si está."""
    r = pygame.Rect(int(m.x - m.ancho / 2), int(m.y), m.ancho, m.alto)
    pygame.draw.rect(s, P.SOMBRA, r.move(3, 4), border_radius=9)
    pygame.draw.rect(s, P.NEGRO, r, border_radius=9)
    pygame.draw.rect(s, P.CROMO[2], r.inflate(-2, -2), border_radius=8)
    pygame.draw.rect(s, P.BLANCO, r.inflate(-4, -4), 2, border_radius=8)
    vidrio = pygame.Rect(r.x + MARCO + 3, r.y + MARCO, m.ancho - 2 * MARCO - 6, m.alto - 2 * MARCO)
    for y in range(vidrio.h):
        for x in range(vidrio.w):
            brillo = 1.3 if (x + y) % 70 < 12 or 18 < (x + y) % 70 < 22 else 0
            s.set_at((vidrio.x + x, vidrio.y + y), P.trama(P.AZULEJO, 3.6 - y / 70 + brillo, x, y))
    pygame.draw.rect(s, P.NEGRO, vidrio.inflate(2, 2), 1)
    # Bombillas a los lados, como un espejo de camarín.
    for y in range(r.y + 16, r.bottom - 10, 24):
        for x in (r.x + 5, r.right - 6):
            pygame.draw.circle(s, P.CROMO[0], (x, y), 4)
            pygame.draw.circle(s, (255, 250, 222), (x, y), 3)
            s.set_at((x - 1, y - 1), P.BLANCO)


def _lavamanos(s: pygame.Surface, m: Monumento) -> None:
    r = pygame.Rect(int(m.x - m.ancho / 2), int(m.y), m.ancho, m.alto)
    pygame.draw.rect(s, P.SOMBRA, r.inflate(4, 4).move(3, 4), border_radius=6)
    pygame.draw.rect(s, P.NEGRO, r.inflate(4, 4), border_radius=6)
    pygame.draw.rect(s, P.LOZA[3], r, border_radius=5)
    pygame.draw.rect(s, P.BLANCO, (r.x, r.y, r.w, r.h - 15), border_radius=5)
    pygame.draw.line(s, P.LOZA[0], (r.left, r.bottom - 15), (r.right - 1, r.bottom - 15))
    for i in range(4):
        puerta = pygame.Rect(r.x + 3 + i * 30, r.bottom - 12, 27, 10)
        pygame.draw.rect(s, P.CELESTE[2], puerta)
        pygame.draw.rect(s, P.CELESTE[1], puerta, 1)
        pygame.draw.rect(s, P.CROMO[0], (puerta.centerx - 2, puerta.y + 3, 5, 2))
    # Grifo cromado entre los dos lavabos.
    x, y = r.centerx, r.y + 5
    pygame.draw.rect(s, P.NEGRO, (x - 4, y - 7, 9, 20), border_radius=3)
    pygame.draw.rect(s, P.CROMO[2], (x - 2, y - 5, 5, 16))
    pygame.draw.line(s, P.BLANCO, (x - 1, y - 4), (x - 1, y + 9))


def _alfombras(s: pygame.Surface, mapa: Mapa) -> None:
    """Alfombra redonda en cada zona segura. Se pinta solo sobre el piso libre."""
    capa = s.copy()
    for x, y, r in mapa.santuarios:
        pygame.draw.circle(capa, P.CELESTE[0], (x, y), r)
        pygame.draw.circle(capa, P.BLANCO, (x, y), r - 2)
        pygame.draw.circle(capa, P.CELESTE[2], (x, y), r - 7)
        for radio in range(int(r) - 14, 6, -9):
            puntos = max(8, radio * 2)
            for i in range(puntos):
                a = math.tau * i / puntos
                capa.fill(P.CELESTE[3] if i % 2 else P.CELESTE[1], (round(x + math.cos(a) * radio), round(y + math.sin(a) * radio), 2, 1))
    for f in range(FILAS):
        for c in range(COLUMNAS):
            if mapa.libre[f][c]:
                s.blit(capa, (c * T, f * T), (c * T, f * T, T, T))


def _planta(s: pygame.Surface, x: int, y: int) -> None:
    pygame.draw.ellipse(s, P.SOMBRA, (x - 8, y + 5, 19, 7))
    for a in range(-4, 5):
        punta = (x + a * 3, y - 17 + abs(a) * 2)
        pygame.draw.line(s, P.NEGRO, (x, y), punta, 4)
        pygame.draw.line(s, P.JADE[1 + a % 2], (x, y), punta, 2)
    pygame.draw.rect(s, P.NEGRO, (x - 7, y - 2, 15, 13), border_radius=3)
    pygame.draw.rect(s, P.BLANCO, (x - 5, y, 11, 9), border_radius=2)
    pygame.draw.rect(s, P.CELESTE[1], (x - 5, y + 4, 11, 2))


def _botella(s: pygame.Surface, x: int, y: int) -> None:
    pygame.draw.ellipse(s, P.SOMBRA, (x - 5, y + 6, 14, 6))
    pygame.draw.rect(s, P.NEGRO, (x - 5, y - 8, 11, 19), border_radius=3)
    pygame.draw.rect(s, P.CELESTE[1], (x - 3, y - 6, 7, 15), border_radius=2)
    pygame.draw.rect(s, P.BLANCO, (x - 3, y - 1, 7, 5))
    pygame.draw.rect(s, P.NEGRO, (x - 2, y - 13, 5, 6))
    pygame.draw.rect(s, P.BLANCO, (x - 1, y - 12, 3, 4))


def pintar(mapa: Mapa) -> pygame.Surface:
    azar = random.Random(5)
    s = pygame.Surface((ANCHO, ALTO))
    s.fill(P.VACIO)
    baldosas = {tema: [_baldosa(tema, azar) for _ in range(9)] for tema in SUELOS}
    caras = [_cara_muro(azar) for _ in range(4)]
    objetos = [_papel(), _jabon(), _toallas(), _balde()]
    for f in range(FILAS):
        for c in range(COLUMNAS):
            if mapa.libre[f][c]:
                sala = mapa.sala_en(c * T, f * T)
                s.blit(azar.choice(baldosas[sala.tema if sala else "blanco"]), (c * T, f * T))
    _alfombras(s, mapa)
    # Muros: cara frontal arriba, cantos blancos en los demás lados y sombra sobre el piso.
    sombra = pygame.Surface((T, 7), pygame.SRCALPHA)
    for y in range(7):
        pygame.draw.line(sombra, (60, 110, 150, 84 - y * 12), (0, y), (T, y))
    for f in range(FILAS):
        for c in range(COLUMNAS):
            if not mapa.libre[f][c]:
                continue
            x, y = c * T, f * T
            if not mapa.libre[f - 1][c]:
                s.blit(azar.choice(caras), (x, y - T))
                s.blit(sombra, (x, y))
                if f < 2 or not mapa.libre[f - 2][c]:
                    pygame.draw.line(s, P.NEGRO, (x, y - T - 1), (x + T - 1, y - T - 1))
            for libre, r, borde in (
                (mapa.libre[f][c - 1], (x - 7, y, 7, T), ((x - 1, y), (x - 1, y + T - 1))),
                (mapa.libre[f][c + 1], (x + T, y, 7, T), ((x + T, y), (x + T, y + T - 1))),
                (mapa.libre[f + 1][c], (x, y + T, T, 7), ((x, y + T), (x + T - 1, y + T))),
            ):
                if not libre:
                    pygame.draw.rect(s, P.BLANCO, r)
                    pygame.draw.line(s, P.NEGRO, *borde)
    for c, f in mapa.rocas:
        s.blit(objetos[(c * 3 + f) % 4], (c * T, f * T))
    laboratorio.pintar(s)
    for m in mapa.ojos:
        _espejo(s, m)
        for lado in (-1, 1):
            _planta(s, int(m.x + lado * (m.ancho / 2 + 14)), int(m.y + m.alto - 14))
    for m in mapa.estuches:
        _lavamanos(s, m)
        for lado in (-1, 1):
            _botella(s, int(m.x + lado * (m.ancho / 2 + 14)), int(m.y + m.alto - 14))
    for sala in SALAS:
        for c in (sala.x + 0.5, sala.x + sala.ancho - 0.5):
            _planta(s, int(c * T), (sala.y + sala.alto) * T - 16)
    return s


def persona_en_espejo(s, m: Monumento, cam, cara: int, mirada: dict, lentes: dict, t: float, enfermedad=None) -> None:
    """La cara en el espejo: parpadea y sigue al jugador con la mirada."""
    x, y = round(m.x - m.ancho / 2) + MARCO + 3 - cam[0], round(m.y) + MARCO - cam[1]
    if (t * 0.29 + cara * 0.37) % 1 < 0.04:
        s.blit(sintomas.espejo(cara, enfermedad.tipo, enfermedad.nivel, True) if enfermedad else imagen(f"espejo_{cara}_cerrado"), (x, y))
        return
    for lado, (dx, dy) in mirada.items():
        ox, oy = x + 64 + (-21 if lado == "derecho" else 21), y + 60
        pygame.draw.rect(s, (240, 170, 160) if enfermedad else P.HUESO[3], (ox - 20, oy - 14, 40, 28) if enfermedad else (ox - 14, oy - 8, 28, 16))
        r = 5 if cara in B.PERSONAS else 7
        centro = (ox + round(dx), oy + round(dy))
        if lentes[lado]:
            pygame.draw.circle(s, P.CRISTAL[2], centro, r + 2)
            pygame.draw.circle(s, P.CRISTAL[4], centro, r + 1)
        pygame.draw.circle(s, P.IRIS[cara][1], centro, r)
        pygame.draw.circle(s, P.IRIS[cara][3], centro, r - 1)
        if cara in B.GATOS:
            s.fill((12, 12, 20), (centro[0] - 1, centro[1] - 4, 2, 9))
        else:
            pygame.draw.circle(s, (12, 12, 20), centro, 2 if cara in B.PERSONAS else 3)
        s.set_at((centro[0] - 1, centro[1] - 2), P.BLANCO)
        s.set_at((centro[0] - 2, centro[1] - 2), P.BLANCO)
        if enfermedad:
            sintomas.nublar(s, *centro, r + 1, enfermedad.tipo, enfermedad.nivel, cara)
    s.blit(sintomas.espejo(cara, enfermedad.tipo, enfermedad.nivel) if enfermedad else imagen(f"espejo_{cara}"), (x, y))


@lru_cache(maxsize=1)
def penumbra() -> pygame.Surface:
    """Velo celeste muy leve hacia los bordes. Se multiplica sobre la escena."""
    w, h = B.LIENZO[0] // 2, B.LIENZO[1] // 2
    s = pygame.Surface((w, h))
    tonos = [(255, 255, 255), (243, 249, 253), (228, 241, 249), (212, 231, 244)]
    for y in range(h):
        for x in range(w):
            d = math.hypot((x - w / 2) / (w / 2), (y - h / 2) / (h / 2))
            s.set_at((x, y), P.trama(tonos, (d - 0.7) * 4, x, y))
    return pygame.transform.scale(s, B.LIENZO)


@lru_cache(maxsize=2)
def minimapa_base(mapa: Mapa, k: int = 1) -> pygame.Surface:
    """El mapa a `k` píxeles por casilla, con un marco de 2."""
    s = pygame.Surface((COLUMNAS * k + 4, FILAS * k + 4))
    s.fill(P.CROMO[1])
    for f in range(FILAS):
        for c in range(COLUMNAS):
            if mapa.libre[f][c]:
                sala = mapa.sala_en(c * T, f * T)
                s.fill(SUELOS[sala.tema if sala else "blanco"][0 if not sala or sala.tema == "blanco" else 1], (c * k + 2, f * k + 2, k, k))
    pygame.draw.rect(s, P.NEGRO, s.get_rect(), 1)
    return s


def rotulo(s, texto, x, y, color=P.TINTA[0]) -> None:
    escribir(s, texto, x, y, color, 1, P.BLANCO)
