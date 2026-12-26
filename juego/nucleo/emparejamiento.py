from .. import balance as B
from .modelo import Hueco, Lente

LADO_EQUIVOCADO = "Lado equivocado"
RECETA_DISTINTA = "Receta distinta"
OCUPADO = "Ya tiene un lente"


def lado_opuesto(lado: str) -> str:
    return "izquierdo" if lado == "derecho" else "derecho"


def compartimento_para(ojo: str, cruzado: bool = B.CROSSED_CASE) -> str:
    """Compartimento donde se guarda el lente de un ojo."""
    return lado_opuesto(ojo) if cruzado else ojo


def ojo_para(compartimento: str, cruzado: bool = B.CROSSED_CASE) -> str:
    """Ojo al que vuelve el lente de un compartimento: es la regla inversa."""
    return lado_opuesto(compartimento) if cruzado else compartimento


def rechazo(lente: Lente, hueco: Hueco) -> str | None:
    """Causa del rechazo, o None si el lente corresponde. Nunca mira de quién es."""
    if lente.ojo != hueco.ojo:
        return LADO_EQUIVOCADO
    if lente.receta != hueco.receta:
        return RECETA_DISTINTA
    return OCUPADO if hueco.lente else None
