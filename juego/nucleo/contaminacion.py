"""Cuánto se ensucian lentes y estuches. Solo ensucia el golpe de un microbio a quien lleva un lente."""

from .. import balance as B
from .modelo import Lente, Persona

NOMBRE_ESTADO = {"limpio": "Limpio", "sucio": "Sucio", "peligroso": "Peligroso", "critico": "Crítico"}


def limitar(valor: float) -> float:
    return max(0.0, min(float(B.CONTAMINACION_MAX), valor))


def estado_de(valor: float) -> str:
    if valor >= B.CRITICO:
        return "critico"
    if valor >= B.PELIGROSO:
        return "peligroso"
    if valor >= B.SUCIO:
        return "sucio"
    return "limpio"


def perdido(valor: float) -> bool:
    return valor >= B.CONTAMINACION_MAX


def guardar(p: Persona, lente: Lente) -> None:
    """El estuche recibe parte de la suciedad del lente, una sola vez: sacarlo y volver a guardarlo no suma nada."""
    nueva = max(0.0, lente.contaminacion - lente.traspasada)
    p.contaminacion = limitar(p.contaminacion + nueva * B.TRANSFERENCIA)
    lente.traspasada = lente.contaminacion


def limpiar(lente: Lente, puntos: float) -> None:
    lente.contaminacion = limitar(lente.contaminacion - puntos)
    lente.traspasada = min(lente.traspasada, lente.contaminacion)
    if lente.contaminacion <= 0:
        lente.focos.clear()


def pasar_noche(p: Persona) -> None:
    """Nada se ensucia de noche. En un estuche sucio, la suciedad que ya tenía el lente cría hongos: cambia qué infección causa."""
    for lente in p.lentes_guardados():
        if lente.contaminacion >= B.LIMPIO:
            lente.focos["hongo"] += p.contaminacion * B.MOHO


def mostrar(valor: float) -> str:
    """Redondea hacia abajo: solo se lee 100 cuando de verdad se llegó a 100."""
    return str(int(valor))
