"""Pantalla de configuraciones: tres dificultades, categorías a la izquierda y parámetros a la derecha."""

import pygame

from . import balance as B
from .ajustes import PROXIMO_DIA, Ajustes, mostrar
from .arte import paleta as P
from .arte.fuente import escribir, partir
from .vista_menus import caja, fondo

W, H = B.LIENZO
PESTANAS = [pygame.Rect(14 + i * 108, 8, 102, 20) for i in range(3)]
CERRAR = pygame.Rect(W - 116, 8, 102, 20)
# Mantener un botón repite el cambio, cada vez más rápido.
ESPERA, REPITE, REPITE_MAX = 0.35, 0.11, 0.025


def _categoria(i: int) -> pygame.Rect:
    return pygame.Rect(14, 38 + i * 24, 146, 20)


def _fila(i: int) -> pygame.Rect:
    return pygame.Rect(170, 38 + i * 35, W - 184, 32)


def _controles(i: int) -> tuple[pygame.Rect, pygame.Rect, pygame.Rect]:
    """Botones de menos, de más y de restaurar."""
    r = _fila(i)
    return pygame.Rect(r.right - 104, r.y + 6, 20, 20), pygame.Rect(r.right - 26, r.y + 6, 20, 20), pygame.Rect(r.right - 158, r.y + 9, 48, 14)


class VistaAjustes:
    def __init__(self, ajustes: Ajustes, dificultad: int, jugando: int | None = None) -> None:
        self.ajustes, self.dificultad, self.jugando = ajustes, dificultad, jugando
        self.categoria = self.fila = 0
        # Botón o tecla que se mantiene: hacia dónde cambia, hace cuánto y cuándo repite.
        self.sentido, self.hace, self.reloj = 0, 0.0, 0.0
        # Error al guardar, y si ya se mostró.
        self.mensaje, self.avisado = "", False

    @property
    def parametros(self) -> list:
        return list(self.ajustes.categorias.values())[self.categoria] if self.ajustes.categorias else []

    def _cambiar(self, sentido: int) -> str:
        """Devuelve el parámetro que cambió, o nada."""
        if not self.parametros:
            return ""
        p = self.parametros[self.fila]
        return p.campo if self.ajustes.mover(self.dificultad, p, sentido) else ""

    def _apretar(self, sentido: int) -> str:
        self.sentido, self.hace, self.reloj = sentido, 0.0, ESPERA
        return self._cambiar(sentido)

    def soltar(self) -> None:
        self.sentido = 0

    def avanzar(self, dt: float) -> str:
        if not self.sentido:
            return ""
        self.hace += dt
        self.reloj -= dt
        if self.reloj > 0:
            return ""
        self.reloj = max(REPITE_MAX, REPITE - self.hace * 0.03)
        p = self.parametros[self.fila]
        # Un sí o no no se repite: parpadearía.
        return "" if type(self.ajustes.valor(self.dificultad, p.campo)) is bool else self._cambiar(self.sentido)

    def tecla(self, k: int) -> str:
        """Devuelve «cerrar», el parámetro que cambió o nada."""
        n = len(self.parametros)
        if k in (pygame.K_ESCAPE, pygame.K_p, pygame.K_RETURN):
            return "cerrar"
        if k == pygame.K_TAB and n:
            self.categoria, self.fila = (self.categoria + 1) % len(self.ajustes.categorias), 0
        elif pygame.K_1 <= k <= pygame.K_3:
            self.dificultad = k - pygame.K_1
        elif not n:
            return ""
        elif k in (pygame.K_UP, pygame.K_w):
            self.fila = (self.fila - 1) % n
        elif k in (pygame.K_DOWN, pygame.K_s):
            self.fila = (self.fila + 1) % n
        elif k in (pygame.K_LEFT, pygame.K_a, pygame.K_MINUS):
            return self._apretar(-1)
        elif k in (pygame.K_RIGHT, pygame.K_d, pygame.K_PLUS):
            return self._apretar(1)
        elif k == pygame.K_r:
            return self._restaurar()
        return ""

    def _restaurar(self) -> str:
        campo = self.parametros[self.fila].campo
        return campo if self.ajustes.restaurar(self.dificultad, campo) else ""

    def clic(self, pos) -> str:
        if CERRAR.collidepoint(pos):
            return "cerrar"
        for i, r in enumerate(PESTANAS):
            if r.collidepoint(pos):
                self.dificultad = i
        for i in range(len(self.ajustes.categorias)):
            if _categoria(i).collidepoint(pos):
                self.categoria, self.fila = i, 0
                return ""
        for i, p in enumerate(self.parametros):
            if not _fila(i).collidepoint(pos):
                continue
            self.fila = i
            menos, mas, vuelve = _controles(i)
            if menos.collidepoint(pos):
                return self._apretar(-1)
            if mas.collidepoint(pos):
                return self._apretar(1)
            if vuelve.collidepoint(pos) and self.ajustes.cambiado(self.dificultad, p.campo):
                return self._restaurar()
        return ""

    # --- Dibujo ---

    def dibujar(self, s: pygame.Surface, raton) -> None:
        fondo(s)
        for i, (r, d) in enumerate(zip(PESTANAS, B.DIFICULTADES)):
            caja(s, r, P.CELESTE[1] if i == self.dificultad else P.CELESTE[3])
            escribir(s, d.nombre + (" (en juego)" if i == self.jugando else ""), *r.center, P.TINTA[0], 1, P.BLANCO)
        caja(s, CERRAR, P.CELESTE[2] if CERRAR.collidepoint(raton) else P.CELESTE[3])
        escribir(s, "(Esc) guardar", *CERRAR.center, P.TINTA[0], 1, P.BLANCO)
        if not self.ajustes.categorias:
            escribir(s, "No se encontró parametros.py", W // 2, H // 2, P.ROJO, 2, P.BLANCO)
            return
        for i, nombre in enumerate(self.ajustes.categorias):
            r = _categoria(i)
            caja(s, r, P.CELESTE[1] if i == self.categoria else P.CELESTE[2] if r.collidepoint(raton) else P.BLANCO)
            escribir(s, nombre, r.x + 7, r.centery, P.TINTA[0], 1, P.BLANCO, "izquierda")
        for i, p in enumerate(self.parametros):
            self._parametro(s, i, p, raton)
        p = self.parametros[self.fila]
        if self.mensaje:
            texto, color = self.mensaje, P.ROJO
        elif self.jugando is not None and self.dificultad != self.jugando:
            texto, color = f"Estás jugando en {B.DIFICULTADES[self.jugando].nombre}: esto no cambia la partida actual", P.NARANJA
        elif p.campo in PROXIMO_DIA:
            texto, color = "Este se nota desde el próximo día", P.NARANJA
        else:
            texto, color = "Este se nota al instante", P.AZUL
        escribir(s, texto, 402, H - 22, color, 1, P.BLANCO)
        escribir(s, "Flechas: elegir y cambiar  ·  Tab: categoría  ·  1 a 3: dificultad  ·  R: volver al valor inicial", W // 2, H - 8, P.TINTA[1], 1, P.BLANCO)

    def _parametro(self, s, i: int, p, raton) -> None:
        r, (menos, mas, vuelve) = _fila(i), _controles(i)
        cambiado = self.ajustes.cambiado(self.dificultad, p.campo)
        caja(s, r, P.CELESTE[3] if i == self.fila else P.BLANCO, P.AZUL if i == self.fila else P.NEGRO)
        lineas = partir(p.ayuda, 272)[:2]
        escribir(s, p.nombre, r.x + 8, r.y + (16 if not lineas else 10 if len(lineas) == 1 else 6), P.TINTA[0], 1, P.BLANCO, "izquierda")
        for k, linea in enumerate(lineas):
            escribir(s, linea, r.x + 8, r.y + (21 if len(lineas) == 1 else 15 + k * 10), P.TINTA[1], 1, P.BLANCO, "izquierda")
        for b, signo in ((menos, "-"), (mas, "+")):
            caja(s, b, P.CELESTE[1] if b.collidepoint(raton) else P.CELESTE[2])
            escribir(s, signo, *b.center, P.TINTA[0], 2, P.BLANCO)
        escribir(s, mostrar(self.ajustes.valor(self.dificultad, p.campo)), (menos.right + mas.x) // 2, r.centery, P.NARANJA if cambiado else P.AZUL, 2, P.BLANCO)
        if cambiado:
            caja(s, vuelve, P.CELESTE[2] if vuelve.collidepoint(raton) else P.BLANCO)
            escribir(s, "Inicial", *vuelve.center, P.TINTA[0], 1, P.BLANCO)
