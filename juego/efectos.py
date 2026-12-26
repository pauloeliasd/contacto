"""Partículas, textos flotantes y sacudida. Solo decoran: usan su propio azar, no el de la partida."""

import math
import random

from .arte import paleta as P
from .arte.fuente import escribir

MAXIMO = 180


class Efectos:
    def __init__(self) -> None:
        self.azar = random.Random()
        self.particulas: list[list] = []
        self.textos: list[list] = []
        self.sacudida = 0.0

    def salpicar(self, x, y, colores, cantidad, fuerza) -> None:
        for _ in range(min(cantidad, MAXIMO - len(self.particulas))):
            a, v = self.azar.uniform(0, math.tau), self.azar.uniform(0.3, 1) * fuerza
            vida = self.azar.uniform(0.25, 0.7)
            self.particulas.append([x, y, math.cos(a) * v, math.sin(a) * v, vida, self.azar.choice(colores)])

    def flotar(self, texto, x, y, color) -> None:
        self.textos.append([texto, x, y, 1.5, color])

    def actualizar(self, dt: float) -> None:
        self.sacudida = max(0.0, self.sacudida - dt)
        for p in self.particulas:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[2] *= 1 - 3 * dt
            p[3] *= 1 - 3 * dt
            p[4] -= dt
        self.particulas = [p for p in self.particulas if p[4] > 0]
        for t in self.textos:
            t[2] -= 16 * dt
            t[3] -= dt
        self.textos = [t for t in self.textos if t[3] > 0]

    def dibujar(self, s, cam=(0, 0)) -> None:
        for x, y, _, _, vida, color in self.particulas:
            tam = 3 if vida > 0.35 else 2
            s.fill(P.BLANCO, (int(x - cam[0]) - 1, int(y - cam[1]) - 1, tam + 2, tam + 2))
            s.fill(color, (int(x - cam[0]), int(y - cam[1]), tam, tam))
        for texto, x, y, _, color in self.textos:
            escribir(s, texto, x - cam[0], y - cam[1], color, 2, P.BLANCO)
