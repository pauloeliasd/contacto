"""Cómo se ve cada enfermedad. Deforma y pinta las mismas caras, cada vez peor del nivel 1 al 4.

Las medidas van en unidades de cabeza (ver herramientas/generar_caras.py): los ojos están en x = ±0.335, y = 0.10.
"""

import math
import random
from functools import lru_cache

import pygame

from .. import balance as B
from . import paleta as P
from .caras import imagen

OJO_X, OJO_Y = 0.335, 0.10
# Tinte de la piel, inflamación y secreción de cada enfermedad.
PIEL = {"conjuntivitis": (226, 130, 130), "virus": (206, 140, 176), "bacteria": (150, 170, 70), "ameba": (120, 125, 175), "hongo": (150, 145, 115)}
HINCHAZON = {"conjuntivitis": (206, 48, 66), "virus": (176, 44, 96), "bacteria": (150, 22, 50), "ameba": (110, 40, 120), "hongo": (130, 70, 40)}
PUS = {
    "conjuntivitis": P._c("a07a1c", "dcb84a", "f4de8a", "fff8d8"), "virus": P._c("b06a88", "eab4c6", "f8dce4", "ffffff"),
    "bacteria": P._c("7d7a1e", "b9b23a", "dcd663", "f6f3b4"), "ameba": P._c("6f86a8", "a3b9d2", "cfdfee", "ffffff"), "hongo": P._c("5e6b48", "99a37c", "cdd2b4", "f3f4e4")}
VENA = {"conjuntivitis": (206, 30, 44), "virus": (176, 36, 84), "bacteria": (165, 20, 36), "ameba": (96, 40, 130), "hongo": (140, 60, 40)}


def _bulto(s: pygame.Surface, x: float, y: float, radio: float, zoom: float) -> None:
    """Hincha una zona: la agranda desde el centro y se une suave en el borde."""
    copia, n = s.copy(), max(6, int(radio / 4))
    for i in range(1, n):
        r = radio * (1 - i / n)
        k = i / n
        z = 1 + (zoom - 1) * k * k * (3 - 2 * k)
        lado, origen = max(2, round(r * 2)), max(1, round(r * 2 / z))
        zona = pygame.Rect(0, 0, origen, origen)
        zona.center = (round(x), round(y))
        if not copia.get_rect().contains(zona):
            continue
        parche = pygame.transform.scale(copia.subsurface(zona), (lado, lado)).convert_alpha()
        molde = pygame.Surface((lado, lado), pygame.SRCALPHA)
        pygame.draw.circle(molde, (255, 255, 255, 255), (lado / 2, lado / 2), lado / 2)
        parche.blit(molde, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        # Se borra antes de pegar, para que también crezca el hueco transparente del ojo.
        pygame.draw.circle(s, (0, 0, 0, 0), (round(x), round(y)), lado / 2 - 2)
        s.blit(parche, (round(x - lado / 2), round(y - lado / 2)))


def _halo(s, x, y, rx, ry, color, fuerza, pasos=9) -> None:
    """Mancha que se desvanece hacia afuera."""
    capa = pygame.Surface((round(rx * 2) + 2, round(ry * 2) + 2), pygame.SRCALPHA)
    for i in range(pasos):
        k = 1 - i / pasos
        r = pygame.Rect(0, 0, round(rx * 2 * k), round(ry * 2 * k))
        r.center = capa.get_rect().center
        pygame.draw.ellipse(capa, (*color, round(fuerza * (i + 1) / pasos)), r)
    s.blit(capa, (round(x - rx), round(y - ry)))


def _vena(s, azar, x, y, angulo, largo, color, grosor, limites=(0, 9999)) -> None:
    """Vena ramificada. No sale de `limites` (x mínimo y máximo): así no cruza el borde de la cara."""
    pasos = max(3, int(largo / 4))
    for i in range(pasos):
        angulo += azar.uniform(-0.55, 0.55)
        nx, ny = x + math.cos(angulo) * largo / pasos, y + math.sin(angulo) * largo / pasos
        if not limites[0] < nx < limites[1]:
            return
        pygame.draw.line(s, color, (x, y), (nx, ny), max(1, round(grosor * (1 - i / pasos))))
        if azar.random() < 0.22 and largo > 12:
            _vena(s, azar, nx, ny, angulo + azar.choice((-0.9, 0.9)), largo * 0.4, color, grosor * 0.6, limites)
        x, y = nx, ny


def _goteo(s, azar, x, y, largo, ancho, rampa) -> None:
    """Secreción espesa que cuelga, con una gota al final."""
    ancho = max(1, ancho)
    for paso in range(int(largo)):
        a = ancho * (0.7 + 0.3 * math.sin(paso * 0.35 + x))
        s.fill(rampa[1], (round(x - a), round(y + paso), max(1, round(a * 2)), 1))
        s.fill(rampa[2], (round(x - a * 0.4), round(y + paso), max(1, round(a * 0.7)), 1))
    pygame.draw.circle(s, rampa[0], (round(x), round(y + largo)), round(ancho * 1.5) + 1)
    pygame.draw.circle(s, rampa[1], (round(x), round(y + largo)), max(1, round(ancho * 1.5)))
    pygame.draw.circle(s, rampa[3], (round(x - ancho * 0.5), round(y + largo - ancho * 0.5)), max(1, round(ancho * 0.45)))


def _pustula(s, x, y, r, rampa, borde) -> None:
    pygame.draw.circle(s, borde, (round(x), round(y)), max(1, round(r * 1.45)))
    pygame.draw.circle(s, rampa[1], (round(x), round(y)), max(1, round(r)))
    pygame.draw.circle(s, rampa[2], (round(x - r * 0.15), round(y - r * 0.15)), max(1, round(r * 0.7)))
    if r >= 2:
        pygame.draw.circle(s, rampa[3], (round(x - r * 0.35), round(y - r * 0.4)), max(1, round(r * 0.28)))


def _costras(s, azar, x, y, rx, ry, cuantas, tam, rampa) -> None:
    """Lagañas secas pegadas alrededor del ojo."""
    for _ in range(cuantas):
        a = azar.uniform(0, math.tau)
        px, py, r = x + math.cos(a) * rx, y + math.sin(a) * ry, max(1.0, azar.uniform(0.5, 1) * tam)
        pygame.draw.circle(s, rampa[0], (round(px), round(py)), round(r) + 1)
        pygame.draw.circle(s, rampa[1], (round(px), round(py)), max(1, round(r)))
        pygame.draw.circle(s, rampa[2], (round(px - r * 0.3), round(py - r * 0.3)), max(1, round(r * 0.5)))


def _ramas(s, azar, x, y, angulo, largo, grosor) -> None:
    """Úlcera viral: ramas finas con un botón en cada punta."""
    fin = (x + math.cos(angulo) * largo, y + math.sin(angulo) * largo)
    for g, color in ((grosor + 2, (70, 130, 110, 200)), (grosor, (190, 250, 210, 255))):
        pygame.draw.line(s, color, (x, y), fin, max(1, round(g)))
    pygame.draw.circle(s, (190, 250, 210, 255), fin, max(1, round(grosor * 1.1)))
    if largo > 5:
        for giro in (-0.7, 0.6):
            _ramas(s, azar, *fin, angulo + giro + azar.uniform(-0.25, 0.25), largo * azar.uniform(0.5, 0.68), grosor * 0.75)


def _moho(s, azar, x, y, r, rampa) -> None:
    """Colonia peluda: filamentos hacia afuera con esporas en la punta."""
    for i in range(round(26 + r * 2)):
        a, l = azar.uniform(0, math.tau), r * azar.uniform(0.55, 1.15)
        fin = (x + math.cos(a) * l, y + math.sin(a) * l)
        pygame.draw.line(s, rampa[azar.choice((0, 1, 1, 2))], (x, y), fin, 1)
        s.fill(rampa[3] if i % 3 else rampa[0], (round(fin[0]), round(fin[1]), max(1, round(r / 9)), max(1, round(r / 9))))
    for _ in range(round(8 + r)):
        a, l = azar.uniform(0, math.tau), r * azar.uniform(0, 0.6)
        pygame.draw.circle(s, rampa[azar.choice((1, 2, 2, 3))], (round(x + math.cos(a) * l), round(y + math.sin(a) * l)), max(1, round(r / 7)))


def _seta(s, x, y, alto, inclina) -> None:
    """Hongo que brota de la piel."""
    px, py, a = x + inclina * alto, y - alto, max(1, alto * 0.16)
    pygame.draw.line(s, P.NEGRO, (x, y), (px, py), round(a * 2) + 2)
    pygame.draw.line(s, (226, 214, 184), (x, y), (px, py), max(1, round(a * 2)))
    r = pygame.Rect(0, 0, round(alto * 1.15), round(alto * 0.8))
    r.midbottom = (round(px), round(py + alto * 0.18))
    pygame.draw.ellipse(s, P.NEGRO, r.inflate(2, 2))
    pygame.draw.ellipse(s, (142, 82, 58), r)
    pygame.draw.ellipse(s, (184, 116, 80), (r.x + r.w * 0.15, r.y + r.h * 0.1, r.w * 0.55, r.h * 0.45))
    for dx, dy in ((0.25, 0.45), (0.6, 0.3), (0.72, 0.6)):
        pygame.draw.circle(s, (240, 226, 190), (round(r.x + r.w * dx), round(r.y + r.h * dy)), max(1, round(alto * 0.07)))


def _ameba(s, azar, x, y, r) -> None:
    """Ameba translúcida que asoma, con seudópodos y núcleo."""
    capa = pygame.Surface((round(r * 5), round(r * 5)), pygame.SRCALPHA)
    c = r * 2.5
    puntos = []
    n = 26
    for i in range(n):
        a = math.tau * i / n
        l = r * (1.0 + 0.55 * max(0, math.sin(a * 3 + x)) + azar.uniform(-0.08, 0.08))
        puntos.append((c + math.cos(a) * l, c + math.sin(a) * l))
    pygame.draw.polygon(capa, (196, 216, 240, 185), puntos)
    pygame.draw.polygon(capa, (70, 84, 140, 255), puntos, max(1, round(r / 9)))
    for _ in range(5):
        a, l = azar.uniform(0, math.tau), r * azar.uniform(0.3, 0.75)
        pygame.draw.circle(capa, (240, 247, 255, 220), (c + math.cos(a) * l, c + math.sin(a) * l), max(1, r * 0.13))
    pygame.draw.circle(capa, (120, 70, 150, 255), (c, c), max(1, r * 0.32))
    pygame.draw.circle(capa, (60, 28, 90, 255), (c, c), max(1, r * 0.14))
    s.blit(capa, (round(x - c), round(y - c)))


def _pintar(s: pygame.Surface, cx: float, cy: float, escala: float, tipo: str, n: int, semilla: int, foto: bool) -> None:
    """Síntomas sobre una cara. (cx, cy) es el punto medio entre los ojos y `escala`, los píxeles por unidad."""
    azar = random.Random(semilla * 10 + len(tipo))
    e = escala

    def en(x, y):
        return cx + x * e, cy - (y - OJO_Y) * e

    # Primero se deforma la cara: los ojos se hinchan, uno más que el otro, y salen bultos.
    if n >= 2:
        for lado in (-1, 1):
            zoom = {2: 1.08, 3: 1.22, 4: 1.34}[n] + (0.16 * (n - 2) if lado == (1 if semilla % 2 else -1) else 0)
            _bulto(s, *en(lado * OJO_X, OJO_Y), 0.30 * e, zoom)
    if n >= 3:
        for x, y in ((-0.42, -0.36), (0.38, -0.46), (0.10, 0.56))[: n - 1]:
            _bulto(s, *en(x, y), 0.20 * e, 1.7)
    hueco = pygame.mask.from_surface(s, 127).to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(255, 255, 255, 0))

    _halo(s, *en(0, -0.05), 0.78 * e, 0.90 * e, PIEL[tipo], 34 * n)
    for lado in (-1, 1):
        x, y = en(lado * OJO_X, OJO_Y - 0.02)
        _halo(s, x, y, (0.24 + 0.045 * n) * e, (0.20 + 0.045 * n) * e, HINCHAZON[tipo], 70 + 38 * n)
        for _ in range((0, 2, 6, 10, 16)[n]):
            a = azar.uniform(0, math.tau)
            _vena(s, azar, x + math.cos(a) * 0.2 * e, y + math.sin(a) * 0.15 * e, a, (0.10 + 0.08 * n) * e, VENA[tipo], max(1.0, 0.012 * e), (cx - 0.66 * e, cx + 0.66 * e))
    rampa = PUS[tipo]
    lejos_de_ojos = lambda x, y: all(math.hypot(x - l * OJO_X, y - OJO_Y) > 0.26 for l in (-1, 1))  # noqa: E731
    puntos = [(x, y) for x, y in ((azar.uniform(-0.56, 0.56), azar.uniform(-0.62, 0.52)) for _ in range(120)) if lejos_de_ojos(x, y)]
    if tipo == "conjuntivitis":
        for lado in (-1, 1):
            _costras(s, azar, *en(lado * OJO_X, OJO_Y), 0.20 * e, 0.15 * e, (0, 5, 12, 20, 32)[n], (0.012 + 0.007 * n) * e, rampa)
    elif tipo == "virus":
        # Racimos de ampollas transparentes cerca de los ojos y de la boca.
        for k in range((0, 1, 3, 6, 10)[n]):
            x, y = puntos[k]
            for _ in range(3 + n):
                _pustula(s, *en(x + azar.uniform(-0.07, 0.07), y + azar.uniform(-0.06, 0.06)), azar.uniform(0.016, 0.03) * e, rampa, HINCHAZON[tipo])
    elif tipo == "bacteria":
        for x, y in puntos[: (0, 0, 7, 17, 34)[n]]:
            _pustula(s, *en(x, y), azar.uniform(0.018, 0.018 + 0.013 * n) * e, rampa, HINCHAZON[tipo])
        if n == 4:
            # Piel muerta alrededor del ojo y jirones que cuelgan.
            for lado in (-1, 1):
                for _ in range(16):
                    a = azar.uniform(0, math.tau)
                    x, y = en(lado * OJO_X + math.cos(a) * 0.27, OJO_Y + math.sin(a) * 0.22)
                    pygame.draw.circle(s, azar.choice(((46, 26, 34), (70, 34, 38), (30, 22, 30))), (round(x), round(y)), round(azar.uniform(0.02, 0.05) * e))
    elif tipo == "hongo":
        for x, y in puntos[: (0, 0, 4, 9, 16)[n]]:
            _moho(s, azar, *en(x, y), azar.uniform(0.05, 0.05 + 0.025 * n) * e, rampa)
        for x, y, alto, inclina in ((0.50, 0.36, 0.20, 0.3), (-0.46, -0.30, 0.17, -0.5), (0.05, 0.58, 0.26, -0.1), (-0.30, 0.50, 0.19, -0.3), (0.44, -0.40, 0.22, 0.4), (-0.56, 0.22, 0.20, -0.6))[: (0, 0, 0, 3, 6)[n]]:
            _seta(s, *en(x, y), alto * e, inclina)
    else:
        for x, y in puntos[: (0, 0, 3, 5, 8)[n]]:
            _halo(s, *en(x, y), 0.10 * e, 0.08 * e, (70, 40, 110), 130)
        for x, y in puntos[10: 10 + (0, 0, 0, 3, 6)[n]]:
            _ameba(s, azar, *en(x, y), (0.045 + 0.012 * n) * e)
    # Secreción que baja desde los ojos.
    for lado in (-1, 1):
        for i in range((0, 1, 2, 4, 6)[n]):
            dx = azar.uniform(-0.15, 0.15)
            x, y = en(lado * OJO_X + dx, OJO_Y - 0.12 * math.sqrt(1 - (dx / 0.19) ** 2))
            largo = azar.uniform(0.05, 0.02 + 0.13 * n) * e
            _goteo(s, azar, x, y, largo, (0.008 + 0.006 * n) * e, rampa if n > 1 else P.CRISTAL[2:])
    if foto:
        # En el retrato los ojos ya están pintados: se nublan aquí.
        for lado in (-1, 1):
            nublar(s, *en(lado * OJO_X, OJO_Y), 0.085 * e * (1 + 0.12 * (n - 1)), tipo, n, semilla)
        if tipo == "ameba" and n == 4:
            _ameba(s, azar, *en(-OJO_X - 0.10, OJO_Y - 0.10), 0.10 * e)
            _ameba(s, azar, *en(OJO_X + 0.08, OJO_Y - 0.14), 0.12 * e)
    s.blit(hueco, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)


def nublar(s: pygame.Surface, x: float, y: float, r: float, tipo: str, n: int, semilla: int = 0) -> None:
    """Lesión sobre el iris de radio `r`, según lo que se ve en cada infección."""
    azar = random.Random(semilla + 5)
    capa = pygame.Surface((round(r * 2.4) + 2,) * 2, pygame.SRCALPHA)
    c = capa.get_width() / 2
    velo = {"conjuntivitis": (244, 206, 196), "virus": (214, 236, 226), "bacteria": (226, 222, 170), "ameba": (222, 232, 244), "hongo": (236, 234, 212)}[tipo]
    pygame.draw.circle(capa, (*velo, (0, 30, 60, 105, 165)[n]), (c, c), r)
    if tipo == "virus" and n >= 2:
        for i in range(n - 1):
            _ramas(capa, azar, c - r * 0.1, c + r * 0.1, math.tau * i / (n - 1) + 0.6, r * (0.22 + 0.06 * n), max(1.0, r / 26))
        molde = pygame.Surface(capa.get_size(), pygame.SRCALPHA)
        pygame.draw.circle(molde, (255, 255, 255, 255), (c, c), r)
        capa.blit(molde, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    elif tipo == "bacteria" and n >= 2:
        # Úlcera redonda, y pus que se deposita abajo dentro del ojo (hipopión).
        ux, uy, ur = c + r * 0.22, c - r * 0.10, r * (0.16 + 0.12 * n)
        for k, color in ((1.18, (150, 60, 50, 170)), (1.0, (214, 206, 130, 235)), (0.62, (246, 243, 205, 255))):
            pygame.draw.circle(capa, color, (ux, uy), max(1, ur * k))
        if n >= 3:
            nivel = c + r * (0.55 if n == 3 else 0.20)
            for fila in range(int(nivel), int(c + r)):
                medio = math.sqrt(max(0.0, r * r - (fila - c) ** 2))
                pygame.draw.line(capa, (*PUS[tipo][2], 240), (c - medio, fila), (c + medio, fila))
    elif tipo == "ameba" and n >= 2:
        # Anillo blanco, el signo típico; antes se ven los nervios inflamados.
        for _ in range(4 + n * 2):
            a = azar.uniform(0, math.tau)
            pygame.draw.line(capa, (244, 248, 255, 200), (c + math.cos(a) * r * 0.95, c + math.sin(a) * r * 0.95), (c + math.cos(a + 0.2) * r * 0.5, c + math.sin(a + 0.2) * r * 0.5), max(1, round(r / 40)))
        if n >= 3:
            for i in range(60):
                a = math.tau * i / 60
                l = r * (0.62 + azar.uniform(-0.05, 0.05))
                pygame.draw.circle(capa, (250, 252, 255, 235), (c + math.cos(a) * l, c + math.sin(a) * l), max(1, r * (0.07 + 0.03 * (n - 2))))
    elif tipo == "hongo" and n >= 2:
        # Mancha de bordes plumosos con otras satélite.
        manchas = [(0.1, -0.05, 0.20 + 0.10 * n)] + [(azar.uniform(-0.75, 0.75), azar.uniform(-0.7, 0.7), 0.13) for _ in range((n - 2) * 5)]
        for dx, dy, tam in manchas:
            mx, my = c + dx * r, c + dy * r
            for _ in range(round(30 + 60 * tam)):
                a, l = azar.uniform(0, math.tau), r * tam * azar.uniform(0.8, 1.5)
                pygame.draw.line(capa, (244, 242, 226, 215), (mx, my), (mx + math.cos(a) * l, my + math.sin(a) * l), max(1, round(r / 60)))
            pygame.draw.circle(capa, (250, 249, 238, 245), (mx, my), max(1, r * tam * 0.75))
    s.blit(capa, (round(x - c), round(y - c)))


@lru_cache(maxsize=12)
def retrato(cara: int, tipo: str, nivel: int) -> pygame.Surface:
    s = imagen(f"cara_{cara}").copy()
    _pintar(s, 320, 180, 172, tipo, nivel, cara, True)
    return s


@lru_cache(maxsize=48)
def espejo(cara: int, tipo: str, nivel: int, cerrado: bool = False) -> pygame.Surface:
    s = imagen(f"espejo_{cara}" + ("_cerrado" if cerrado else "")).copy()
    _pintar(s, 64, 60, 62, tipo, nivel, cara, False)
    return s


@lru_cache(maxsize=8)
def parpado(cara: int, volteada: bool, tipo: str, nivel: int) -> pygame.Surface:
    """Piel alrededor del ojo gigante."""
    s = imagen(f"parpado_{cara}", volteada).copy()
    hueco = pygame.mask.from_surface(s, 127).to_surface(setcolor=(255, 255, 255, 255), unsetcolor=(255, 255, 255, 0))
    azar, rampa = random.Random(cara + nivel), PUS[tipo]
    w, h = s.get_size()
    tinte = pygame.Surface((w, h), pygame.SRCALPHA)
    tinte.fill((*HINCHAZON[tipo], 26 * nivel))
    s.blit(tinte, (0, 0))
    tinte.fill((*PIEL[tipo], 14 * nivel))
    s.blit(tinte, (0, 0))
    borde = [(w / 2 + math.cos(a) * 290, h / 2 + math.sin(a) * 168) for a in (azar.uniform(0, math.tau) for _ in range(90))]
    for x, y in borde[: 9 * nivel]:
        a = math.atan2(y - h / 2, x - w / 2)
        _vena(s, azar, x, y, a, 26 + 18 * nivel, VENA[tipo], 2.4)
    if tipo == "conjuntivitis":
        _costras(s, azar, w / 2, h / 2, 262, 150, 22 * nivel, 5 + 3 * nivel, rampa)
    elif tipo == "virus":
        for x, y in borde[40: 40 + (0, 2, 5, 9, 15)[nivel]]:
            for _ in range(5 + nivel):
                _pustula(s, x + azar.uniform(-20, 20), y + azar.uniform(-18, 18), azar.uniform(5, 10), rampa, HINCHAZON[tipo])
    elif tipo == "bacteria":
        for x, y in borde[40: 40 + (0, 3, 8, 15, 26)[nivel]]:
            _pustula(s, x, y, azar.uniform(6, 7 + 4 * nivel), rampa, HINCHAZON[tipo])
    elif tipo == "hongo":
        for x, y in borde[40: 40 + (0, 1, 4, 8, 14)[nivel]]:
            _moho(s, azar, x, y, azar.uniform(16, 18 + 9 * nivel), rampa)
        for x, y in borde[70: 70 + (0, 0, 0, 3, 7)[nivel]]:
            _seta(s, x, y, 60, azar.uniform(-0.4, 0.4))
    s.blit(hueco, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
    # Lagañas y secreción que cruzan el borde del párpado.
    for _ in range((0, 4, 8, 14, 22)[nivel]):
        x = w / 2 + azar.uniform(-210, 210)
        y = h / 2 - 138 * math.sqrt(max(0.05, 1 - ((x - w / 2) / 245) ** 2))
        _goteo(s, azar, x, y, azar.uniform(10, 16 + 17 * nivel), azar.uniform(2, 2.5 + nivel), rampa)
    if tipo == "ameba" and nivel >= 3:
        for _ in range((nivel - 2) * 3):
            a = azar.uniform(0, math.tau)
            _ameba(s, azar, w / 2 + math.cos(a) * 200, h / 2 + math.sin(a) * 115, azar.uniform(16, 26))
    return s


@lru_cache(maxsize=8)
def venas_del_globo(cara: int, tipo: str, nivel: int) -> pygame.Surface:
    """Capa que va sobre lo blanco del ojo."""
    s, azar = pygame.Surface(B.LIENZO, pygame.SRCALPHA), random.Random(cara)
    s.fill((205, 40, 48, 26 * nivel))
    w, h = B.LIENZO
    for _ in range(9 + 15 * nivel):
        a = azar.uniform(0, math.tau)
        _vena(s, azar, w / 2 + math.cos(a) * 270, h / 2 + math.sin(a) * 160, a + math.pi, 60 + 24 * nivel, (176, 18, 34), 1.6 + nivel * 0.4)
    return s


@lru_cache(maxsize=8)
def lesion(tipo: str, nivel: int, r: int) -> pygame.Surface:
    s = pygame.Surface((round(r * 2.6),) * 2, pygame.SRCALPHA)
    nublar(s, s.get_width() / 2, s.get_width() / 2, r, tipo, nivel)
    return s
