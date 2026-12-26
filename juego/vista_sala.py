"""Pantallas del cooperativo: crear o unirse, y la sala de espera."""

import pygame

from . import balance as B
from .arte import objetos
from .arte import paleta as P
from .arte.fuente import escribir

W, H = B.LIENZO
CX = W // 2
CAMPOS = {"nombre": pygame.Rect(CX - 130, 104, 260, 28), "direccion": pygame.Rect(CX + 14, 206, 250, 28)}
LARGO = {"nombre": 10, "direccion": 40}
CREAR = pygame.Rect(CX - 264, 206, 250, 28)
UNIRSE = pygame.Rect(CX + 14, 242, 250, 28)
VOLVER = pygame.Rect(12, 10, 100, 20)
CONFIGURAR = pygame.Rect(W - 148, 10, 136, 20)
EMPEZAR = pygame.Rect(CX - 100, 326, 200, 26)


def _campo(s, r: pygame.Rect, texto: str, vacio: str, activo: bool, t: float) -> None:
    pygame.draw.rect(s, P.AZUL if activo else P.NEGRO, r.inflate(4, 4))
    pygame.draw.rect(s, P.BLANCO, r)
    cursor = "-" if activo and int(t * 2) % 2 else ""
    if texto or activo:
        escribir(s, texto + cursor, r.x + 8, r.centery, P.TINTA[0], 2 if len(texto) < 19 else 1, None, "izquierda")
    else:
        escribir(s, vacio, r.x + 8, r.centery, P.TINTA[2], 1, None, "izquierda")


def cooperativo(s, app) -> None:
    app._fondo(s)
    app._titulo(s, "Cooperativo", 48, 4)
    app._boton(s, "(Esc) volver", VOLVER, 1)
    escribir(s, "Tu nombre", CX, 93, P.TINTA[0], 1, P.BLANCO)
    _campo(s, CAMPOS["nombre"], app.textos["nombre"], "Escribe tu nombre", app.campo == "nombre", app.tiempo)
    for x, titulo, texto in ((CREAR.centerx, "Crear", "Tu computador lleva la partida"), (UNIRSE.centerx, "Unirse", "Escribe la dirección de tu amigo")):
        escribir(s, titulo, x, 168, P.AZUL, 2, P.BLANCO)
        escribir(s, texto, x, 188, P.TINTA[0], 1, P.BLANCO)
    app._boton(s, "Crear partida", CREAR)
    _campo(s, CAMPOS["direccion"], app.textos["direccion"], "Vacía: este mismo computador", app.campo == "direccion", app.tiempo)
    app._boton(s, "Unirse", UNIRSE)
    escribir(s, "Todos tienen que estar en la misma red wifi", CX, 300, P.TINTA[1], 1, P.BLANCO)
    if app.mensaje:
        app._parrafo(s, app.mensaje, 322, P.ROJO, 1)


def sala(s, app, tarjeta) -> None:
    app._fondo(s)
    red, jugadores = app.red, app.red.nombres()
    app._titulo(s, "Sala", 34, 4)
    app._boton(s, "(Esc) salir", VOLVER, 1)
    escribir(s, f"Jugadores: {len(jugadores)}/{B.JUGADORES_MAX}", CX, 74, P.TINTA[0], 1, P.BLANCO)
    for i in range(B.JUGADORES_MAX):
        r = pygame.Rect(26 + i * 120, 86, 108, 70)
        hay = i < len(jugadores)
        pygame.draw.rect(s, P.NEGRO if hay else P.CROMO[1], r.inflate(2, 2), border_radius=4)
        pygame.draw.rect(s, P.BLANCO if hay else P.LOZA[3], r, border_radius=3)
        if hay:
            numero, nombre = jugadores[i]
            objetos.jugador(s, r.centerx, r.y + 34, 0, 0, None, app.tiempo + i, True, False, numero)
            escribir(s, nombre + (" (tú)" if numero == red.numero else ""), r.centerx, r.bottom - 10, P.TINTA[0], 1, P.BLANCO)
        else:
            escribir(s, "Libre", *r.center, P.TINTA[2], 1, P.BLANCO)
    if red.es_anfitrion:
        escribir(s, f"Dile a tus amigos esta dirección: {app.direccion}", CX, 180, P.AZUL, 2, P.BLANCO)
        escribir(s, "Si no pueden entrar, permite las conexiones de Python en el cortafuegos de este computador", CX, 200, P.TINTA[1], 1, P.BLANCO)
    escribir(s, red.aviso, CX, 218, P.NARANJA, 1, P.BLANCO)
    escribir(s, "Dificultad" if red.es_anfitrion else "Dificultad: la elige quien creó la partida", CX, 234, P.TINTA[0], 1, P.BLANCO)
    for i, d in enumerate(B.DIFICULTADES):
        r, elegida = tarjeta(i), i == app.elegido
        pygame.draw.rect(s, P.NEGRO, r.inflate(4, 4))
        pygame.draw.rect(s, P.CELESTE[1 if elegida else 3], r)
        pygame.draw.rect(s, P.BLANCO, r, 2 if elegida else 1)
        escribir(s, d.nombre, r.centerx, r.y + 20, P.TINTA[0], 2, P.BLANCO)
        escribir(s, f"Revivir: {d.segundos_para_revivir:g} s", r.centerx, r.y + 42, P.TINTA[0], 1, P.BLANCO)
    if red.es_anfitrion:
        app._boton(s, "Empezar", EMPEZAR)
        app._boton(s, "(O) Configuraciones", CONFIGURAR, 1)
        escribir(s, "En la partida: P y luego C", CONFIGURAR.centerx, 39, P.TINTA[1], 1, P.BLANCO)


def tarjeta_sala(i: int) -> pygame.Rect:
    """Botón de cada dificultad en la sala."""
    return pygame.Rect(26 + i * 200, 248, 188, 62)
