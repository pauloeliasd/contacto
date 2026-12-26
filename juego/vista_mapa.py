"""Mapa completo: dónde está cada paciente, dónde está su estuche y el camino entre los dos."""

import math

import pygame

from . import balance as B
from .arte import escenario, objetos
from .arte import paleta as P
from .arte.fuente import escribir
from .nucleo.mapa import LABORATORIO, T
from .vista_menus import caja, casilla_marcada, fondo

W, H = B.LIENZO
K = 4  # píxeles por casilla
ORIGEN = (2, 2)
LISTA_X = 460
CERRAR = pygame.Rect(LISTA_X, 4, 176, 16)
COLOR = {"guardar": P.NARANJA, "devolver": P.AZUL, "curar": P.ROJO}


def _fila(i: int, n: int) -> pygame.Rect:
    alto = min(18, 270 // max(1, n))
    return pygame.Rect(LISTA_X, 38 + i * alto, 176, alto - 1)


def orden(partida) -> list:
    """Primero quienes tienen algo pendiente."""
    pendientes = {id(t.persona) for t in partida.tareas()}
    return sorted(partida.personas, key=lambda p: (id(p) not in pendientes, p.puesto))


def _punto(x: float, y: float) -> tuple[int, int]:
    return ORIGEN[0] + 2 + round(x / T * K), ORIGEN[1] + 2 + round(y / T * K)


def persona_en(pos, partida, mapa):
    """Paciente bajo el mouse, en la lista o en el mapa."""
    lista = orden(partida)
    for i, p in enumerate(lista):
        if _fila(i, len(lista)).collidepoint(pos):
            return p
    for p in lista:
        if any(math.dist(pos, _punto(*m.frente)) < 9 for m in (mapa.ojos[p.puesto], mapa.estuches[p.puesto])):
            return p
    return None


def _ojo(s, x, y, color, grande: bool) -> None:
    r = pygame.Rect(0, 0, 15 if grande else 13, 9 if grande else 7)
    r.center = x, y
    pygame.draw.ellipse(s, P.NEGRO, r.inflate(2, 2))
    pygame.draw.ellipse(s, P.BLANCO, r)
    pygame.draw.circle(s, color, (x, y), 3)


def _estuche(s, x, y, color, grande: bool) -> None:
    d = 4 if grande else 3
    for borde, tono in ((1, P.NEGRO), (0, color)):
        for lado in (-1, 1):
            pygame.draw.circle(s, tono, (x + lado * d, y), d + borde)


def _camino(s, puntos: list, color, t: float) -> None:
    """Guiones que avanzan en el sentido del viaje."""
    puntos, recorrido = [_punto(*p) for p in puntos], 0.0
    for a, b in zip(puntos, puntos[1:]):
        largo = math.dist(a, b)
        for i in range(int(largo)):
            if (recorrido + i - t * 14) % 9 < 5:
                k = i / largo
                s.fill(color, (round(a[0] + (b[0] - a[0]) * k) - 1, round(a[1] + (b[1] - a[1]) * k) - 1, 2, 2))
        recorrido += largo


def dibujar(s: pygame.Surface, mundo, raton, elegido, t: float) -> None:
    """`elegido`: paciente fijado con un clic. El que está bajo el mouse tiene prioridad."""
    p, mapa = mundo.partida, mundo.mapa
    fondo(s)
    s.blit(escenario.minimapa_base(mapa, K), ORIGEN)
    x, y = _punto((LABORATORIO.x + LABORATORIO.ancho / 2) * T, (LABORATORIO.y + LABORATORIO.alto / 2) * T)
    escribir(s, "Laboratorio", x, y + 8, P.JADE[0], 1, P.BLANCO)
    pendientes = {}
    for tarea in p.agenda():
        if not tarea.hecha:
            pendientes[id(tarea.persona)] = tarea.accion
    mira = persona_en(raton, p, mapa) or elegido
    lista = orden(p)
    # Los que no piden nada quedan debajo y apagados.
    for q in sorted(lista, key=lambda q: (id(q) in pendientes, q is mira)):
        accion = pendientes.get(id(q))
        apagado = accion is None and q is not mira or mira is not None and q is not mira
        color = P.TINTA[2] if apagado else COLOR.get(accion, P.TINTA[0])
        ojos, altar = _punto(*mapa.ojos[q.puesto].frente), _punto(*mapa.estuches[q.puesto].frente)
        _ojo(s, *ojos, color, not apagado)
        _estuche(s, *altar, color, not apagado)
        escribir(s, q.nombre, ojos[0], ojos[1] - 10, color, 1, P.BLANCO)
        escribir(s, q.nombre, altar[0], altar[1] - 10, color, 1, P.BLANCO)
    if mira:
        accion = pendientes.get(id(mira))
        ojos, altar = mapa.ojos[mira.puesto].frente, mapa.estuches[mira.puesto].frente
        desde, hasta = (altar, ojos) if accion == "devolver" else (ojos, altar)
        primero = [(mundo.x, mundo.y), *mapa.camino((mundo.x, mundo.y), ojos if accion == "curar" else desde)]
        _camino(s, primero, P.TINTA[1], t)
        tramo = [] if accion == "curar" else [desde, *mapa.camino(desde, hasta)]
        _camino(s, tramo, COLOR.get(accion, P.AZUL), t)
        largo = lambda c: sum(math.dist(a, b) for a, b in zip(c, c[1:]))  # noqa: E731
        ida, viaje = round(largo(primero) / B.VELOCIDAD_LAGRIMA), round(largo(tramo) / B.VELOCIDAD_LENTE)
        escribir(s, f"Llegar: {ida} s" + (f"  ·  Con el lente: {viaje} s" if tramo else ""), LISTA_X + 88, H - 26, P.AZUL, 1, P.BLANCO)
    for e in mundo.enemigos:
        if e.tipo in B.JEFES:
            x, y = _punto(e.x, e.y)
            pygame.draw.circle(s, P.ROJO, (x, y), 4 + int(t * 4) % 2)
            escribir(s, B.JEFES[e.tipo].nombre, x, y - 10, P.ROJO, 1, P.BLANCO)
    for j in p.jugadores:
        if j.estado != "fuera":
            x, y = _punto(j.x, j.y)
            pygame.draw.circle(s, P.NEGRO, (x, y), 6)
            pygame.draw.circle(s, objetos.COLOR_JUGADOR[j.numero][0], (x, y), 5)
            pygame.draw.circle(s, P.BLANCO, (x, y), 2)
            escribir(s, "Tú" if j is p.activo else j.nombre, x, y + 11, P.TINTA[0], 1, P.BLANCO)

    caja(s, CERRAR, P.CELESTE[2] if CERRAR.collidepoint(raton) else P.CELESTE[3])
    escribir(s, "(M) cerrar", *CERRAR.center, P.TINTA[0], 1, P.BLANCO)
    escribir(s, "Clic en un paciente: ver su camino", LISTA_X + 88, 29, P.TINTA[1], 1, P.BLANCO)
    hechas = {id(tarea.persona) for tarea in p.agenda() if tarea.hecha}
    for i, q in enumerate(lista):
        r, accion = _fila(i, len(lista)), pendientes.get(id(q))
        pygame.draw.rect(s, P.CELESTE[1] if q is elegido else P.CELESTE[2] if q is mira else P.BLANCO if accion else P.LOZA[3], r, border_radius=2)
        pygame.draw.circle(s, COLOR.get(accion, P.TINTA[2]), (r.x + 9, r.centery), 3)
        escribir(s, q.nombre, r.x + 18, r.centery, P.TINTA[0] if accion else P.TINTA[1], 1, P.BLANCO, "izquierda")
        if accion:
            escribir(s, accion, r.right - 6, r.centery, COLOR[accion], 1, P.BLANCO, "derecha")
        elif id(q) in hechas:
            casilla_marcada(s, r.right - 11, r.centery, True)
    # Qué es cada dibujo.
    _ojo(s, LISTA_X + 34, H - 9, P.TINTA[1], True)
    escribir(s, "ojos", LISTA_X + 46, H - 9, P.TINTA[0], 1, P.BLANCO, "izquierda")
    _estuche(s, LISTA_X + 98, H - 9, P.TINTA[1], True)
    escribir(s, "estuche", LISTA_X + 110, H - 9, P.TINTA[0], 1, P.BLANCO, "izquierda")
