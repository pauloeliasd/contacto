"""Boris, el encargado del laboratorio: pasea, conversa y prepara lo que se deja en la mezcla."""

import math
import random

from .. import balance as B
from .mapa import MUEBLES

# Recorrido de cada preparación: mueble, qué hace ahí y qué parte del trabajo le toma.
ETAPAS = (
    ("armario", "Reúne los químicos", 0.2),
    ("mesa", "Muele la mezcla", 0.3),
    ("alambique", "Destila", 0.35),
    ("mesa", "Envasa", 0.15),
)
# Lo que hace cuando no hay nada que preparar.
PASEO = ("pizarra", "microscopio", "planta", "libros", "alambique", "mesa")


def etapa(falta: float, total: float) -> int:
    """Paso de la preparación según los segundos de trabajo que faltan."""
    hecho, suma = 1 - falta / total if total else 1.0, 0.0
    for i, (_, _, parte) in enumerate(ETAPAS[:-1]):
        suma += parte
        if hecho < suma - 1e-9:
            return i
    return len(ETAPAS) - 1


class Boris:
    def __init__(self, dia: int) -> None:
        # Azar propio: sus paseos no cambian lo que pasa en el resto del mapa.
        self.azar = random.Random(dia)
        self.lugar = "mesa"
        self.x, self.y = MUEBLES["mesa"].puesto
        self.mira = (0.0, 1.0)
        self.ruta: list[tuple[float, float]] = []
        self.anda = self.trabaja = self.saludo = False
        self.reloj = 3.0
        self.dice, self._reloj_dice = "", 0.0

    @property
    def en_puesto(self) -> bool:
        return not self.ruta

    @property
    def usa(self) -> str | None:
        """Mueble que está usando ahora."""
        return self.lugar if self.en_puesto and self.mira == MUEBLES[self.lugar].mira else None

    def decir(self, texto: str, segundos: float = 2.6) -> None:
        self.dice, self._reloj_dice = texto, segundos

    def _ir(self, mapa, lugar: str) -> None:
        destino = MUEBLES[lugar].puesto
        # Se omiten las casillas de los extremos: sale de donde está y llega justo al puesto.
        self.lugar, self.ruta = lugar, mapa.camino((self.x, self.y), destino)[1:-1] + [destino]

    def avanzar(self, mundo, dt: float) -> None:
        mesa, total = mundo.partida.mesa, mundo.partida.dificultad.segundos_mezcla
        self._reloj_dice -= dt
        if self._reloj_dice <= 0:
            self.dice = ""
        if not self.saludo and not self.dice and mundo.mapa.en_laboratorio(mundo.x, mundo.y):
            self.saludo = True
            self.decir("¡Hola! Pasa, pasa")
        self.anda = False
        self.trabaja = mesa.encargo is not None and not mesa.listo
        if self.trabaja:
            lugar = ETAPAS[etapa(mesa.falta, total)][0]
            if lugar != self.lugar:
                self._ir(mundo.mapa, lugar)
        elif math.dist((self.x, self.y), (mundo.x, mundo.y)) < B.BORIS_ATIENDE:
            # Se detiene a conversar.
            d = math.dist((self.x, self.y), (mundo.x, mundo.y)) or 1
            self.mira = ((mundo.x - self.x) / d, (mundo.y - self.y) / d)
            return
        elif self.en_puesto:
            self.reloj -= dt
            if self.reloj <= 0:
                self._ir(mundo.mapa, self.azar.choice([m for m in PASEO if m != self.lugar]))
        if self.ruta:
            self._caminar((B.BORIS_APURADO if self.trabaja else B.BORIS_PASEA) * dt)
            if self.ruta:
                return
            self.reloj = self.azar.uniform(3, 7)
        self.mira = MUEBLES[self.lugar].mira
        if self.trabaja:
            mesa.falta = max(0.0, mesa.falta - dt)
            if mesa.listo:
                self.reloj = 3.0
                self.decir("¡Listo! Recógelo en la mesa", 4)

    def _caminar(self, paso: float) -> None:
        self.anda = True
        while self.ruta and paso > 0:
            dx, dy = self.ruta[0][0] - self.x, self.ruta[0][1] - self.y
            d = math.hypot(dx, dy)
            if d <= paso:
                self.x, self.y = self.ruta.pop(0)
                paso -= d
            else:
                self.x, self.y = self.x + dx / d * paso, self.y + dy / d * paso
                self.mira = (dx / d, dy / d)
                paso = 0
