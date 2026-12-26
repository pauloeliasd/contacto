"""Datos del juego. Nada en `nucleo` importa pygame."""

from collections import Counter
from dataclasses import dataclass, field

from .medicina import Enfermedad

LADOS = ("derecho", "izquierdo")


@dataclass(frozen=True)
class Receta:
    """Valores en dioptrías. `eje` solo existe si hay astigmatismo."""

    esfera: float
    cilindro: float = 0.0
    eje: int | None = None

    def __str__(self) -> str:
        partes = [f"{self.esfera:.2f}"]
        if self.cilindro:
            partes.append(f"{self.cilindro:.2f}")
        if self.eje is not None:
            partes.append(f"{self.eje}°")
        return " / ".join(partes)


@dataclass
class Lente:
    ojo: str
    receta: Receta
    contaminacion: float = 0.0
    # Parte de esa suciedad que ya pasó a un estuche.
    traspasada: float = 0.0
    # Si lo tocó un microbio en el traslado actual.
    tocado: bool = False
    # Cuánto ensució cada microbio, por la enfermedad que causa.
    focos: Counter = field(default_factory=Counter)


@dataclass
class Hueco:
    """Lugar donde cabe un lente: un ojo o un compartimento del estuche."""

    tipo: str  # ojo, estuche
    lado: str
    # Ojo cuyo lente corresponde aquí, ya aplicada la regla del cruce.
    ojo: str
    receta: Receta
    lente: Lente | None = None


@dataclass
class Persona:
    nombre: str
    # Número de su cara: persona, perro o gato (ver balance.py).
    cara: int
    # Índice de su puesto en el mapa (ojos y estuche).
    puesto: int
    ojos: dict[str, Hueco]
    estuche: dict[str, Hueco]
    # ausente: usa sus lentes y no pide nada. puesto: pide guardarlos. guardado: sin ellos, porque están en el estuche o por una
    # infección. espera: los pide de vuelta.
    estado: str = "ausente"
    # Lo que pide hoy (guardar, devolver, curar o todavía nada) y si ya se cumplió. Pide una sola cosa por día.
    pedido: str = ""
    hecho: bool = False
    # Día en que llegó.
    llegada: int = 0
    contaminacion: float = 0.0
    # Lentes entregados sin un solo toque en la tarea actual.
    limpios: int = 0
    enfermedad: Enfermedad | None = None

    @property
    def presente(self) -> bool:
        return self.estado in ("puesto", "espera")

    def lentes_guardados(self) -> list[Lente]:
        return [h.lente for h in self.estuche.values() if h.lente]


@dataclass
class Resumen:
    dia: int
    toques: int
    puntos: int
    vida: float = 0.0
    frasco: float = 0.0
