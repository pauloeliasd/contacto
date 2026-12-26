"""Convierte el estado del juego en datos simples y de vuelta. Solo conoce las clases de esta lista."""

from collections import Counter
from dataclasses import fields

from ..balance import Dificultad
from ..nucleo.enemigos import Enemigo
from ..nucleo.jugador import Jugador
from ..nucleo.mapa import MUEBLES
from ..nucleo.medicina import Enfermedad, Inventario, Mesa
from ..nucleo.modelo import Hueco, Lente, Persona, Receta, Resumen
from ..nucleo.mundo import Charco, Escupitajo, Evento, Gota, Objeto, Onda

# Lo que un invitado no necesita para dibujar.
_OMITE = {
    Jugador: {
        "origen", "hueco", "rastro", "direccion", "correr", "limpia", "ayuda", "dispara", "apunta", "gatillo", "recarga", "mira",
        "estamina", "agotada", "acido", "remoto", "destino", "silencio", "x", "y", "vx", "vy",
    },
    Enemigo: {"huella", "ruta", "paso", "paseo", "memoria", "presa", "ve", "atasco", "esquive", "lado", "descanso", "flanco", "huida", "huyo"},
}
_CLASES = (
    Dificultad, Enemigo, Jugador, Enfermedad, Inventario, Mesa, Hueco, Lente, Persona, Receta, Resumen,
    Charco, Escupitajo, Evento, Gota, Objeto, Onda,
)
CAMPOS = {c: [f.name for f in fields(c) if f.name not in _OMITE.get(c, ())] for c in _CLASES}
_POR_NOMBRE = {c.__name__: c for c in _CLASES}

PARTIDA = ("dificultad", "fase", "dia", "puntos", "racha", "toques", "frasco", "personas", "mesa", "cofre", "preparadas", "tandas", "pedidos", "titulo_derrota", "causa_derrota", "resumen", "jugadores")
MUNDO = ("enemigos", "gotas", "escupitajos", "charcos", "ondas", "objetos")
# Lo que se mueve: el invitado lo muestra con un pequeño retraso, siempre fluido. El resto se aplica en cuanto llega.
MOVIL = ("enemigos", "gotas", "escupitajos", "charcos", "ondas", "sitios", "boris")
BORIS = ("lugar", "x", "y", "mira", "anda", "trabaja", "dice")


def codificar(v):
    if isinstance(v, float):
        return round(v, 2)
    if v is None or isinstance(v, (int, str)):
        return v
    if isinstance(v, (list, tuple)):
        return [codificar(x) for x in v]
    if isinstance(v, Counter):
        return {"~Counter": {k: codificar(n) for k, n in v.items()}}
    if isinstance(v, dict):
        return {k: codificar(x) for k, x in v.items()}
    return {"~" + type(v).__name__: [codificar(getattr(v, c)) for c in CAMPOS[type(v)]]}


def decodificar(v):
    if isinstance(v, list):
        return [decodificar(x) for x in v]
    if not isinstance(v, dict):
        return v
    if len(v) == 1:
        (clave, datos), = v.items()
        if clave == "~Counter":
            return Counter(datos)
        if clave.startswith("~"):
            clase = _POR_NOMBRE[clave[1:]]
            return clase(**dict(zip(CAMPOS[clase], decodificar(datos), strict=True)))
    return {k: decodificar(x) for k, x in v.items()}


def foto(partida, mundo) -> dict:
    """Todo lo que cambia durante el juego, por secciones."""
    return {
        **{c: codificar(getattr(partida, c)) for c in PARTIDA},
        **{c: codificar(getattr(mundo, c)) for c in MUNDO},
        "sitios": {str(j.numero): codificar([j.x, j.y, j.vx, j.vy]) for j in partida.jugadores},
        "boris": {**{c: codificar(getattr(mundo.boris, c)) for c in BORIS}, "ruta": len(mundo.boris.ruta)},
    }


def revelar_boris(boris, datos: dict) -> None:
    for c in BORIS:
        setattr(boris, c, datos[c])
    boris.mira = tuple(datos["mira"])
    if boris.lugar not in MUEBLES:
        raise KeyError(boris.lugar)
    boris.ruta = [(boris.x, boris.y)] * bool(datos["ruta"])
