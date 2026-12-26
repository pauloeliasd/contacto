"""Acciones puntuales de un jugador. Son lo único que un invitado puede pedir por la red: aquí se revisa todo."""

from .partida import Partida


def _usar(m, accion: str, puesto: int | None = None, tipo: str | None = None, lado: str | None = None) -> bool:
    o = m.buscar(accion, puesto, tipo, lado)
    if o is None:
        m.avisar("Alguien se adelantó")
        return False
    m.usar(o)
    return True


def _elegir(m, i: int) -> bool:
    inv = m.partida.inventario
    vale = 0 <= i < len(inv.pilas())
    if vale:
        inv.elegido = i
    return vale


def _mover(m, origen: str, cual, clave: str, destino: str) -> bool:
    """`clave` es el químico que el jugador vio: la mezcla es compartida y pudo haber cambiado."""
    inv, mesa = m.partida.inventario, m.partida.mesa
    if origen not in ("inventario", "mezcla", "estante") or destino not in ("inventario", "mezcla", "estante"):
        return False
    if origen == "estante":
        cual = clave
    else:
        items = [q for q, _ in inv.pilas()] if origen == "inventario" else mesa.mezcla
        if clave not in items:
            return False
        if type(cual) is not int or not 0 <= cual < len(items) or items[cual] != clave:
            cual = items.index(clave)
    return mesa.mover(inv, origen, cual, destino)


ORDENES = {
    "usar": (_usar, (str, (int, type(None)), (str, type(None)), (str, type(None)))),
    "elegir": (_elegir, (int,)),
    "usar_item": (lambda m: m.usar_item(), ()),
    "dar_item": (lambda m: m.dar_item(), ()),
    "mover": (_mover, (str, (int, str), str, str)),
    "guardar": (lambda m: m.partida.mesa.guardar_todo(m.partida.inventario), ()),
    "vaciar": (lambda m: m.partida.mesa.vaciar(m.partida.inventario), ()),
    "mezclar": (lambda m: m.mezclar(), ()),
    "listo": (lambda m, fase: m.partida.votar(fase), (str,)),
}
_EN_LABORATORIO = ("mover", "guardar", "vaciar", "mezclar")


def ejecutar(mundo, jugador, nombre: str, args: list):
    """Hace la orden en nombre del jugador. Falso si no corresponde ahora."""
    partida: Partida = mundo.partida
    if nombre not in ORDENES:
        return False
    funcion, tipos = ORDENES[nombre]
    if len(args) != len(tipos) or not all(isinstance(a, t) and type(a) is not bool for a, t in zip(args, tipos)):
        return False
    if nombre != "listo" and (partida.fase != "jornada" or not jugador.en_pie):
        return False
    if nombre in _EN_LABORATORIO and not mundo.mapa.en_laboratorio(jugador.x, jugador.y):
        return False
    with partida.turno(jugador):
        return funcion(mundo, *args)


def pedido(o) -> list:
    """Argumentos de «usar» para una opción de `Mundo.opcion`."""
    return [o.accion, o.persona.puesto if o.persona else None, o.hueco.tipo if o.hueco else None, o.hueco.lado if o.hueco else None]


