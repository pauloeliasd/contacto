"""Escena del lente: retrato, acercamiento a un ojo enorme y dos dedos que lo sacan o lo ponen."""

import math
from functools import lru_cache

import pygame

from .. import balance as B
from . import paleta as P
from . import sintomas
from .caras import imagen, sombra_parpado

ANCHO, ALTO = B.LIENZO
CX, CY = ANCHO // 2, 186
IRIS_R = 94
LENTE_R = 114
# Perros y gatos tienen el iris más grande, y su lente también lo es.
IRIS_MASCOTA, LENTE_MASCOTA = 116, 134
# Dónde están los ojos en el retrato, respecto del centro.
OJO_RETRATO = 58


def radios(cara: int) -> tuple[int, int]:
    """Radio del iris y del lente de una cara."""
    return (IRIS_R, LENTE_R) if cara in B.PERSONAS else (IRIS_MASCOTA, LENTE_MASCOTA)


@lru_cache(maxsize=16)
def iris(cara: int) -> pygame.Surface:
    rampa, r = P.IRIS[cara], radios(cara)[0]
    s = pygame.Surface((r * 2 + 1, r * 2 + 1), pygame.SRCALPHA)
    for y in range(r * 2 + 1):
        for x in range(r * 2 + 1):
            dx, dy = x - r, y - r
            d = math.hypot(dx, dy) / r
            if d > 1:
                continue
            a = math.atan2(dy, dx)
            fibras = math.sin(a * 47 + math.sin(d * 11) * 1.5) * 0.4 + math.sin(a * 83 + d * 14) * 0.3 + math.sin(a * 19) * 0.25
            collar = 0.9 * math.exp(-(((d - 0.50 - 0.02 * math.sin(a * 23)) / 0.07) ** 2))
            nivel = 2.0 + dy / r * 1.5 + fibras + collar - max(0.0, d - 0.80) * 13
            alfa = 255 if d < 0.96 else 150
            s.set_at((x, y), (*P.trama(rampa, nivel, x, y), alfa))
    return s


@lru_cache(maxsize=11)
def _lente(suciedad: int) -> pygame.Surface:
    r = LENTE_R
    s = pygame.Surface((r * 2 + 1, r * 2 + 1), pygame.SRCALPHA)
    t = suciedad / 10
    for y in range(r * 2 + 1):
        for x in range(r * 2 + 1):
            dx, dy = x - r, y - r
            d = math.hypot(dx, dy) / r
            if d > 1:
                continue
            mancha = math.sin(x * 0.13 + 1) + math.sin(y * 0.17) + math.sin((x + y) * 0.09) > 2.2 - t * 3
            if d > 0.985:
                color, alfa = P.CRISTAL[1], 235
            elif d > 0.95:
                color, alfa = P.CRISTAL[4], 215
            elif mancha and suciedad:
                color, alfa = P.trama(P.VERDE, 3 + dy / 60, x, y), 140
            else:
                color, alfa = P.trama(P.CRISTAL, 2.8 + dy / 60, x, y), 22 + int(85 * d ** 4)
            # Reflejo curvo de la ventana.
            if 0.70 < d < 0.80 and -2.7 < math.atan2(dy, dx) < -1.95:
                color, alfa = P.CRISTAL[5], 215
            s.set_at((x, y), (*color, alfa))
    return s


@lru_cache(maxsize=2)
def _dedo(pulgar: bool) -> pygame.Surface:
    s = imagen("pulgar" if pulgar else "indice")
    return pygame.transform.rotate(s, 14 if pulgar else 194)


def preparar() -> None:
    """Carga y pinta lo costoso al abrir el juego, para que la escena entre sin tirones."""
    for i in (*B.PERSONAS, *B.PERROS, *B.GATOS):
        iris(i)
        imagen(f"cara_{i}")
        for volteada in (False, True):
            imagen(f"globo_{i}", volteada)
            sombra_parpado(i, volteada)
    for i in range(11):
        _lente(i)


def retrato(s: pygame.Surface, k: float, cara: int, lado: str, enfermedad=None) -> None:
    """La persona frente al espejo; con k de 0 a 1 se acerca a uno de sus ojos."""
    k = k * k * (3 - 2 * k)
    zoom = 1 + 4.2 * k ** 2
    x = CX + (-OJO_RETRATO if lado == "derecho" else OJO_RETRATO) * min(1.0, k * 1.6)
    r = pygame.Rect(0, 0, round(ANCHO / zoom), round(ALTO / zoom))
    r.center = (round(x), ALTO // 2)
    foto = sintomas.retrato(cara, enfermedad.tipo, enfermedad.nivel) if enfermedad else imagen(f"cara_{cara}")
    r.clamp_ip(foto.get_rect())
    s.blit(pygame.transform.scale(foto.subsurface(r), B.LIENZO), (0, 0))


def ojo_abierto(s: pygame.Surface, cara: int, volteada: bool, x: float, y: float, pupila: int, debajo=None, enfermedad=None) -> None:
    """Globo, iris y párpados. `debajo` dibuja algo entre el iris y los párpados."""
    s.blit(imagen(f"globo_{cara}", volteada), (0, 0))
    if enfermedad:
        s.blit(sintomas.venas_del_globo(cara, enfermedad.tipo, enfermedad.nivel), (0, 0))
    r = radios(cara)[0]
    s.blit(iris(cara), (x - r, y - r))
    for color, borde in ((P.IRIS[cara][0], 2), ((10, 10, 18), 0)):
        if cara in B.GATOS:
            # Pupila rasgada: se ensancha al dilatarse, pero siempre es más alta que ancha.
            ancho, alto = round(pupila * 0.55) + borde, 80 + borde
            pygame.draw.polygon(s, color, [
                (x + ancho * sx * math.cos(a), y - alto * math.sin(a))
                for sx, angulos in ((1, range(-90, 91, 10)), (-1, range(90, -91, -10)))
                for a in (math.radians(g) for g in angulos)
            ])
        else:
            pygame.draw.circle(s, color, (x, y), pupila + borde)
    if enfermedad:
        lesion = sintomas.lesion(enfermedad.tipo, enfermedad.nivel, r)
        s.blit(lesion, (x - lesion.get_width() / 2, y - lesion.get_height() / 2))
    if debajo:
        debajo()
    # Reflejo de la ventana del baño.
    for dx, dy, w, h in ((-46, -50, 15, 19), (-29, -50, 15, 19), (-46, -29, 15, 13), (-29, -29, 15, 13)):
        pygame.draw.rect(s, P.BLANCO, (x + dx, y + dy, w, h))
    pygame.draw.ellipse(s, P.CRISTAL[4], (x + 28, y + 34, 16, 8))
    s.blit(sombra_parpado(cara, volteada), (0, 11))
    s.blit(sintomas.parpado(cara, volteada, enfermedad.tipo, enfermedad.nivel) if enfermedad else imagen(f"parpado_{cara}", volteada), (0, 0))


def _suave(a: float, b: float, t: float) -> float:
    """Avance suavizado de 0 a 1 mientras t va de a hasta b."""
    k = max(0.0, min(1.0, (t - a) / (b - a)))
    return k * k * (3 - 2 * k)


def dibujar(s: pygame.Surface, t: float, cara: int, lado: str, suciedad: float, tiempo: float, enfermedad=None) -> None:
    """Sacar el lente, con t de 0 a 1. Para ponerlo se recorre al revés. `suciedad` va de 0 a 1."""
    llegan, aprietan, levantan, sueltan = _suave(0, 0.3, t), _suave(0.3, 0.45, t), _suave(0.45, 0.76, t), _suave(0.82, 0.96, t)
    # El ojo tiembla de nervios y mira hacia los dedos.
    tiembla = math.sin(tiempo * 38) * 1.2 * llegan * (1 - levantan)
    ix, iy = CX + tiembla + 10 * llegan * (1 - aprietan), CY - 4 * llegan

    lente_r = radios(cara)[1]
    # El lente se dobla entre los dedos, sube hacia la pantalla y al final cae.
    crece = 1 + 0.16 * levantan
    aplasta = 0.24 * aprietan * (1 - sueltan)
    ancho, alto = round(lente_r * 2 * crece * (1 + aplasta * 0.35)), round(lente_r * 2 * crece * (1 - aplasta))
    lx, ly = ix + 46 * levantan, iy - 26 * levantan + 340 * sueltan

    def lente() -> None:
        img = pygame.transform.scale(_lente(min(10, math.ceil(suciedad * 10))), (ancho, alto))
        s.blit(img, (lx - ancho / 2, ly - alto / 2))

    # Puesto, queda bajo los párpados; al pellizcarlo pasa por delante.
    puesto_en_ojo = aprietan < 0.5
    ojo_abierto(s, cara, lado == "izquierdo", ix, iy, round(36 - 14 * llegan + 8 * levantan), lente if puesto_en_ojo else None, enfermedad)
    if not puesto_en_ojo:
        lente()

    # Índice desde arriba y pulgar desde abajo.
    fuera = 260 * (1 - llegan) + 230 * sueltan
    borde = lente_r * crece * (1 - 0.24 * aprietan) - 26
    indice, pulgar = _dedo(False), _dedo(True)
    px, py = ix + 46 * levantan, iy - 26 * levantan
    s.blit(indice, (px - 82 + 0.25 * fuera, py - borde - indice.get_height() - fuera + 30))
    s.blit(pulgar, (px - 58 + 0.25 * fuera, py + borde + fuera - 6))
