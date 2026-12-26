"""Mapa fijo de salas y pasillos en casillas. Las posiciones se dan en píxeles."""

import math
import random
from collections import deque
from dataclasses import dataclass

from .. import balance as B

T = 32
# El mapa es una cuadrícula de 5 x 5 salas con el laboratorio al centro.
COLUMNAS, FILAS = 112, 88
ANCHO, ALTO = COLUMNAS * T, FILAS * T


@dataclass(frozen=True)
class Sala:
    x: int
    y: int
    ancho: int
    alto: int
    tema: str
    nombre: str = ""  # solo el laboratorio lleva nombre


SALAS = (
    Sala(2, 3, 18, 11, "blanco"), Sala(24, 4, 18, 10, "celeste"),
    Sala(46, 3, 18, 11, "agua"), Sala(68, 4, 18, 10, "celeste"), Sala(90, 3, 18, 11, "lila"),
    Sala(3, 20, 15, 11, "agua"), Sala(25, 21, 16, 9, "menta"),
    Sala(46, 20, 18, 11, "blanco"), Sala(69, 21, 15, 9, "celeste"), Sala(91, 20, 16, 11, "menta"),
    Sala(2, 37, 18, 11, "agua"), Sala(25, 38, 15, 10, "lila"),
    Sala(70, 38, 15, 10, "blanco"), Sala(91, 38, 16, 10, "celeste"),
    Sala(3, 54, 16, 11, "agua"), Sala(25, 55, 16, 10, "lila"),
    Sala(46, 55, 18, 10, "blanco"), Sala(69, 54, 16, 11, "menta"), Sala(90, 54, 18, 11, "celeste"),
    Sala(3, 72, 15, 10, "celeste"), Sala(25, 71, 16, 11, "blanco"),
    Sala(47, 72, 16, 10, "agua"), Sala(69, 71, 16, 11, "lila"), Sala(91, 72, 16, 10, "blanco"),
)
# Zona protegida donde se preparan soluciones y medicamentos. No aparecen microbios ni objetos.
LABORATORIO = Sala(47, 40, 16, 8, "laboratorio", "Laboratorio de Boris")


def _pasillos() -> tuple:
    """Une cada sala con sus vecinas. Faltan algunas puertas de arriba a abajo: ahí hay dos muebles contra el muro."""
    filas = [SALAS[:5], SALAS[5:10], (*SALAS[10:12], LABORATORIO, *SALAS[12:14]), SALAS[14:19], SALAS[19:]]
    tramos = []
    for f, fila in enumerate(filas):
        for a, b in zip(fila, fila[1:]):
            # Al laboratorio se entra por la mitad de sus lados.
            y = LABORATORIO.y + 2 if LABORATORIO in (a, b) else min(a.y + a.alto, b.y + b.alto) - 4
            tramos.append((a.x + a.ancho, y, b.x - a.x - a.ancho, 3))
        for c, (a, b) in enumerate(zip(fila, filas[f + 1] if f < 4 else ())):
            if (f, c) in ((1, 0), (2, 2), (2, 4)):
                continue
            x = LABORATORIO.x + 6 if b is LABORATORIO else max(a.x, b.x) + 1
            tramos.append((x, a.y + a.alto, 3, b.y - a.y - a.alto))
    return tuple(tramos)


PASILLOS = _pasillos()
# Un puesto por paciente: casilla central y fila superior de sus ojos y de su estuche. Los primeros quedan más cerca.
PUESTOS_OJOS = (
    (37, 4), (72, 4), (35, 38), (13, 20), (102, 20), (59, 3), (79, 21), (15, 3),
    (36, 55), (15, 37), (94, 54), (59, 55), (36, 71), (103, 3), (102, 72), (13, 72),
)
PUESTOS_ESTUCHE = (
    (59, 20), (80, 38), (36, 21), (28, 4), (81, 4), (94, 3), (80, 54), (50, 3),
    (6, 37), (6, 3), (50, 55), (14, 54), (80, 71), (102, 38), (103, 54), (58, 72),
)
INICIO = (55 * T, 27 * T)


@dataclass(frozen=True)
class Mueble:
    """Mueble del laboratorio: centro, borde superior, ancho y alto de lo que ocupa en el piso."""

    x: float
    y: float
    ancho: int
    alto: int
    # Dónde se para Boris para usarlo y hacia dónde mira.
    puesto: tuple[float, float]
    mira: tuple[float, float]


def _mueble(x, y, ancho, alto, puesto, mira) -> Mueble:
    """Las medidas parten de la esquina del laboratorio."""
    x0, y0 = LABORATORIO.x * T, LABORATORIO.y * T
    return Mueble(x0 + x, y0 + y, ancho, alto, (x0 + puesto[0], y0 + puesto[1]), mira)


# Boris trabaja detrás de la mesa y se la atiende desde el frente. La pizarra cuelga del muro.
MUEBLES = {
    "mesa": _mueble(368, 72, 128, 34, (344, 58), (0.0, 1.0)),
    "armario": _mueble(464, 0, 78, 14, (464, 30), (0.0, -1.0)),
    "alambique": _mueble(260, 190, 60, 28, (304, 208), (-1.0, 0.0)),
    "microscopio": _mueble(464, 188, 72, 28, (464, 174), (0.0, 1.0)),
    "pizarra": _mueble(356, 0, 0, 0, (356, 22), (0.0, -1.0)),
    "libros": _mueble(68, 0, 72, 14, (68, 30), (0.0, -1.0)),
    "planta": _mueble(36, 210, 24, 18, (64, 220), (-1.0, 0.0)),
    "cofre": _mueble(144, 200, 60, 26, (144, 182), (0.0, 1.0)),
}
# Donde se para la gotita para usar la mesa.
MESA_FRENTE = (MUEBLES["mesa"].x, MUEBLES["mesa"].y + MUEBLES["mesa"].alto + 16)
# Donde se para para usar el cofre de vidas.
COFRE_FRENTE = MUEBLES["cofre"].puesto

# Medidas de espejos y lavamanos (ancho, alto) y separación de sus dos huecos respecto del centro.
CARA, CARA_HUECO = (148, 132), 24
# Los espejos cuelgan del muro: empiezan por encima del piso.
CARA_SUBE = 28
ALTAR, ALTAR_HUECO = (124, 58), 29


@dataclass(frozen=True)
class Monumento:
    tipo: str  # ojos, estuche
    puesto: int
    x: float
    y: float
    ancho: int
    alto: int
    separacion: int

    @property
    def frente(self) -> tuple[float, float]:
        return self.x, self.y + self.alto + 14

    def hueco(self, lado: str) -> tuple[float, float]:
        """Punto en el suelo ante cada hueco. En los ojos, el derecho queda a la izquierda."""
        a_la_izquierda = lado == ("derecho" if self.tipo == "ojos" else "izquierdo")
        return self.x + (-self.separacion if a_la_izquierda else self.separacion), self.frente[1]


class Mapa:
    def __init__(self) -> None:
        self.libre = [[False] * COLUMNAS for _ in range(FILAS)]
        self.rocas: set[tuple[int, int]] = set()
        for x, y, ancho, alto in [(s.x, s.y, s.ancho, s.alto) for s in (*SALAS, LABORATORIO)] + list(PASILLOS):
            for f in range(y, y + alto):
                self.libre[f][x:x + ancho] = [True] * ancho
        self.ojos = [Monumento("ojos", i, x * T, y * T - CARA_SUBE, *CARA, CARA_HUECO) for i, (x, y) in enumerate(PUESTOS_OJOS)]
        self.estuches = [
            Monumento("estuche", i, x * T, y * T + 8, *ALTAR, ALTAR_HUECO) for i, (x, y) in enumerate(PUESTOS_ESTUCHE)
        ]
        self.santuarios = [(*m.frente, B.SANTUARIO) for m in self.ojos + self.estuches]
        self._santuarios_en: dict = {}
        for z in self.santuarios:
            n = int((z[2] + 60) // T) + 1
            for c in range(int(z[0] // T) - n, int(z[0] // T) + n + 1):
                for f in range(int(z[1] // T) - n, int(z[1] // T) + n + 1):
                    self._santuarios_en.setdefault((c, f), []).append(z)
        self._poner_rocas()
        self.solidos = [(m.x - m.ancho / 2, m.y, m.x + m.ancho / 2, m.y + m.alto) for m in self.ojos + self.estuches]
        self.solidos += [(m.x - m.ancho / 2, m.y, m.x + m.ancho / 2, m.y + m.alto) for m in MUEBLES.values() if m.ancho]
        # Qué obstáculos y zonas seguras puede haber cerca de cada casilla: evita recorrerlos todos en cada consulta.
        self._solidos_en: dict = {}
        for r in self.solidos:
            for c in range(int(r[0] // T), int(r[2] // T) + 1):
                for f in range(int(r[1] // T), int(r[3] // T) + 1):
                    self._solidos_en.setdefault((c, f), []).append(r)
        self.pasos, self.pasos_jefe = self._pasable(False), self._pasable(True)

    def _pasable(self, jefe: bool) -> list[list[bool]]:
        """Casillas por donde cabe la gotita, o un jefe, que además rodea las zonas seguras."""
        def cabe(x: float, y: float) -> bool:
            if jefe:
                return not self.choca(x, y, B.JEFE_PASO) and not self.en_santuario(x, y, 18)
            return not self.choca(x, y, B.JUGADOR_RADIO)

        return [[cabe((c + 0.5) * T, (f + 0.5) * T) for c in range(COLUMNAS)] for f in range(FILAS)]

    def _poner_rocas(self) -> None:
        """Rocas sueltas, lejos de paredes, pasillos y santuarios: nunca cierran el paso."""
        azar = random.Random(11)
        for s in SALAS:
            for _ in range(s.ancho * s.alto // 26):
                c, f = azar.randrange(s.x + 2, s.x + s.ancho - 2), azar.randrange(s.y + 2, s.y + s.alto - 2)
                x, y = (c + 0.5) * T, (f + 0.5) * T
                if self.en_santuario(x, y, 30) or math.dist((x, y), INICIO) < 60:
                    continue
                if not any(abs(c - rc) <= 1 and abs(f - rf) <= 1 for rc, rf in self.rocas):
                    self.rocas.add((c, f))

    def en_santuario(self, x: float, y: float, margen: float = 0) -> bool:
        """`margen` llega hasta 60."""
        return self.en_laboratorio(x, y, margen) or any(math.hypot(x - sx, y - sy) < r + margen for sx, sy, r in self.santuarios_cerca(x, y))

    def santuarios_cerca(self, x: float, y: float) -> list:
        return self._santuarios_en.get((x // T, y // T), ())

    @staticmethod
    def en_laboratorio(x: float, y: float, margen: float = 0) -> bool:
        s = LABORATORIO
        return s.x * T - margen < x < (s.x + s.ancho) * T + margen and s.y * T - margen < y < (s.y + s.alto) * T + margen

    def casilla_solida(self, c: int, f: int) -> bool:
        if not (0 <= c < COLUMNAS and 0 <= f < FILAS):
            return True
        return not self.libre[f][c] or (c, f) in self.rocas

    def choca(self, x: float, y: float, r: float) -> bool:
        for c in range(int((x - r) // T), int((x + r) // T) + 1):
            for f in range(int((y - r) // T), int((y + r) // T) + 1):
                if self.casilla_solida(c, f):
                    return True
                for x0, y0, x1, y1 in self._solidos_en.get((c, f), ()):
                    if x0 - r < x < x1 + r and y0 - r < y < y1 + r:
                        return True
        return False

    def mover(self, x: float, y: float, dx: float, dy: float, r: float) -> tuple[float, float, bool]:
        """Mueve un círculo deslizándolo por las paredes. Dice si chocó."""
        choque = False
        if self.choca(x + dx, y, r):
            choque = True
        else:
            x += dx
        if self.choca(x, y + dy, r):
            choque = True
        else:
            y += dy
        return x, y, choque

    def visible(self, ax: float, ay: float, bx: float, by: float) -> bool:
        n = int(math.hypot(bx - ax, by - ay) // 14) + 1
        return not any(self.choca(ax + (bx - ax) * i / n, ay + (by - ay) * i / n, 2) for i in range(1, n))

    def sala_en(self, x: float, y: float) -> Sala | None:
        c, f = x // T, y // T
        return next((s for s in (*SALAS, LABORATORIO) if s.x <= c < s.x + s.ancho and s.y <= f < s.y + s.alto), None)

    def campo(self, x: float, y: float, alcance: int) -> dict[tuple[int, int], int]:
        """Pasos que faltan hasta ese punto desde cada casilla a menos de `alcance`, rodeando obstáculos y zonas seguras."""
        a = (int(x // T), int(y // T))
        lejos, cola = {a: 0}, deque([a])
        while cola:
            c, f = v = cola.popleft()
            n = lejos[v] + 1
            if n > alcance:
                break
            for v in ((c + 1, f), (c - 1, f), (c, f + 1), (c, f - 1)):
                if v not in lejos and 0 <= v[0] < COLUMNAS and 0 <= v[1] < FILAS and self.pasos_jefe[v[1]][v[0]]:
                    lejos[v] = n
                    cola.append(v)
        return lejos

    def siguiente(self, campo: dict, x: float, y: float, huir: bool = False) -> tuple[float, float] | None:
        """Centro de la casilla vecina más cercana a la meta de `campo` o, para huir, la más lejana. None si está fuera."""
        c, f = int(x // T), int(y // T)
        aqui = campo.get((c, f))
        mejor, valor = None, aqui
        for dc, df in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            n = campo.get((c + dc, f + df))
            # En diagonal no corta esquinas.
            if n is None or dc and df and ((c + dc, f) not in campo or (c, f + df) not in campo):
                continue
            if valor is None or (n > valor if huir else n < valor):
                mejor, valor = (c + dc, f + df), n
        return ((mejor[0] + 0.5) * T, (mejor[1] + 0.5) * T) if mejor else None

    def camino(self, desde: tuple[float, float], hasta: tuple[float, float], jefe: bool = False) -> list[tuple[float, float]]:
        """Ruta más corta por casillas, como puntos centrales. Vacía si no hay."""
        pasos = self.pasos_jefe if jefe else self.pasos
        a = (int(desde[0] // T), int(desde[1] // T))
        b = (int(hasta[0] // T), int(hasta[1] // T))
        previa: dict = {b: None}
        cola = deque([b])
        while cola and a not in previa:
            c, f = cola.popleft()
            for v in ((c + 1, f), (c - 1, f), (c, f + 1), (c, f - 1)):
                if v not in previa and (v == a or pasos[v[1]][v[0]]):
                    previa[v] = (c, f)
                    cola.append(v)
        ruta, paso = [], a if a in previa else None
        while paso is not None:
            ruta.append(((paso[0] + 0.5) * T, (paso[1] + 0.5) * T))
            paso = previa[paso]
        return ruta
