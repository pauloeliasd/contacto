"""Bacterias (y un virus). Cada tipo tiene su forma de moverse y de atacar.

Un tipo nuevo necesita: datos en balance.MICROBIOS, una función aquí y un dibujo en arte/bacterias.py.
"""

import math
from itertools import count
from dataclasses import dataclass, field

from .. import balance as B
from .mapa import LABORATORIO, T


_numeros = count(1)


@dataclass
class Enemigo:
    tipo: str
    x: float
    y: float
    hogar: tuple[float, float]
    rumbo: float = 0.0
    # Número del jugador que persigue.
    presa: int = 0
    # aviso: anunciándose, aún no hace daño. Los demás estados dependen del tipo.
    estado: str = "aviso"
    reloj: float = B.AVISO
    memoria: float = 0.0
    fase: float = 0.0
    paseo: float = 0.0
    # Cuentas del estreptococo.
    cuerpo: list[list[float]] = field(default_factory=list)
    # Origen y destino del salto, y altura para dibujarlo.
    origen: tuple[float, float] = (0.0, 0.0)
    destino: tuple[float, float] = (0.0, 0.0)
    altura: float = 0.0
    # Jefes: detenido tras golpear, ruta por casillas, punto del rastro que sigue y huella de su cabeza.
    pausa: float = 0.0
    ruta: list = field(default_factory=list)
    paso: int = -1
    huella: list = field(default_factory=list)
    # Inteligencia: si ve a su presa, tiempo sin poder avanzar recto, salto a un lado (cuánto queda, hacia dónde y descanso),
    # lugar que le toca al rodear, retirada en curso y si ya se retiró.
    ve: bool = False
    atasco: float = 0.0
    esquive: float = 0.0
    lado: float = 0.0
    descanso: float = 0.0
    flanco: float | None = None
    huida: float = 0.0
    huyo: bool = False
    # Disparos recibidos. El número lo distingue de los demás en las copias de los invitados.
    heridas: int = 0
    id: int = field(default_factory=_numeros.__next__, repr=False)

    @property
    def alerta(self) -> bool:
        return self.memoria > 0

    @property
    def blindado(self) -> bool:
        """Los disparos le rebotan."""
        return self.estado == "quiste"

    @property
    def peligroso(self) -> bool:
        return self.estado not in ("aviso", "quiste") and self.pausa <= 0 and self.altura < 8


def girar_hacia(actual: float, deseado: float, tope: float) -> float:
    """Gira por el lado corto sin pasar de `tope` radianes."""
    diferencia = math.remainder(deseado - actual, math.tau)
    return actual + max(-tope, min(tope, diferencia))


def _andar(e: Enemigo, mundo, velocidad: float, dt: float) -> bool:
    d = B.MICROBIOS[e.tipo]
    e.x, e.y, choque = mundo.mapa.mover(
        e.x, e.y, math.cos(e.rumbo) * velocidad * dt, math.sin(e.rumbo) * velocidad * dt, d.radio
    )
    return choque


def _pasear(e: Enemigo, mundo, dt: float, velocidad: float) -> None:
    """Ronda su hogar cuando no ve a nadie."""
    e.paseo -= dt
    if e.paseo <= 0:
        e.paseo = mundo.azar.uniform(0.8, 2.0)
        if math.dist((e.x, e.y), e.hogar) > 110:
            e.fase = math.atan2(e.hogar[1] - e.y, e.hogar[0] - e.x)
        else:
            e.fase = mundo.azar.uniform(-math.pi, math.pi)
    e.rumbo = girar_hacia(e.rumbo, e.fase, 3 * dt)
    if _andar(e, mundo, velocidad, dt):
        e.fase = e.rumbo + math.pi * 0.7


def _hacia_jugador(e: Enemigo, mundo) -> float:
    return math.atan2(mundo.y - e.y, mundo.x - e.x)


def _acercarse(e: Enemigo, mundo, dt: float) -> float:
    """Rumbo para atacar: rodea a su presa si la ve y, si no, busca el camino por las puertas."""
    d = math.hypot(mundo.x - e.x, mundo.y - e.y)
    e.atasco -= dt
    if e.ve and e.atasco <= 0:
        if e.flanco is None or d < B.RODEO_CERCA:
            return _hacia_jugador(e, mundo)
        # Da la vuelta por fuera, de a poco: en línea recta pasaría por encima de su presa.
        ahora = math.atan2(e.y - mundo.y, e.x - mundo.x)
        falta = math.remainder(e.flanco - ahora, math.tau)
        a = ahora + max(-0.7, min(0.7, falta))
        x, y = mundo.x + math.cos(a) * B.RODEO_RADIO, mundo.y + math.sin(a) * B.RODEO_RADIO
        if (abs(falta) > 0.25 or math.hypot(x - e.x, y - e.y) > 24) and not mundo.mapa.choca(x, y, 8):
            return math.atan2(y - e.y, x - e.x)
        return _hacia_jugador(e, mundo)
    p = mundo.mapa.siguiente(mundo.campo(), e.x, e.y)
    return math.atan2(p[1] - e.y, p[0] - e.x) if p else _hacia_jugador(e, mundo)


def _avanzar(e: Enemigo, mundo, velocidad: float, dt: float, giro: float, onda: float = 0.0) -> None:
    """Se acerca a su presa. Si choca, por un momento sigue el camino en vez de la línea recta."""
    e.rumbo = girar_hacia(e.rumbo, _acercarse(e, mundo, dt) + onda, giro * dt)
    if _andar(e, mundo, velocidad, dt) and e.atasco <= 0:
        e.atasco = 0.6


def _apuntar(e: Enemigo, mundo, demora: float) -> tuple[float, float]:
    """Dónde estará su presa dentro de `demora` segundos, según su puntería."""
    k = demora * mundo.partida.dificultad.punteria
    x, y = mundo.x + mundo.vx * k, mundo.y + mundo.vy * k
    return (x, y) if mundo.mapa.visible(mundo.x, mundo.y, x, y) else (mundo.x, mundo.y)


def _angulo_a(e: Enemigo, punto: tuple[float, float]) -> float:
    return math.atan2(punto[1] - e.y, punto[0] - e.x)


def _lejos(e: Enemigo, mundo) -> float:
    return math.hypot(mundo.x - e.x, mundo.y - e.y)


def _estreptococo(e: Enemigo, mundo, dt: float) -> None:
    """Rodea serpenteando, se tensa y se lanza como un látigo. Su cadena también toca."""
    v = B.MICROBIOS[e.tipo].velocidad
    e.reloj -= dt
    if e.estado == "tensa":
        e.rumbo = girar_hacia(e.rumbo, _angulo_a(e, _apuntar(e, mundo, _lejos(e, mundo) / B.LATIGO_VELOCIDAD)), 8 * dt)
        if e.reloj <= 0:
            e.estado, e.reloj = "latigo", B.LATIGO_DURA
    elif e.estado == "latigo":
        if _andar(e, mundo, B.LATIGO_VELOCIDAD, dt) or e.reloj <= 0:
            e.estado, e.reloj = "normal", B.LATIGO_DESCANSO
    elif e.alerta:
        if e.ve and e.reloj <= 0 and _lejos(e, mundo) < B.LATIGO_ALCANCE:
            e.estado, e.reloj = "tensa", B.LATIGO_AVISO
        else:
            _avanzar(e, mundo, v, dt, B.CADENA_GIRO * 1.6, math.sin(e.reloj * 5) * B.CADENA_ONDA)
    else:
        _pasear(e, mundo, dt, v * 0.5)


def arrastrar_cadena(e: Enemigo) -> None:
    """Las cuentas del estreptococo siguen a su cabeza. Va después de cualquier cosa que la mueva."""
    if e.tipo != "estreptococo":
        return
    while len(e.cuerpo) < B.CADENA - 1:
        e.cuerpo.append([e.x, e.y])
    px, py = e.x, e.y
    for cuenta in e.cuerpo:
        d = math.hypot(cuenta[0] - px, cuenta[1] - py)
        if d > B.CADENA_PASO:
            cuenta[0] = px + (cuenta[0] - px) * B.CADENA_PASO / d
            cuenta[1] = py + (cuenta[1] - py) * B.CADENA_PASO / d
        px, py = cuenta


def _estafilococo(e: Enemigo, mundo, dt: float) -> None:
    """Se acerca lento y solo se hincha cuando estás a su alcance. Una de sus gotas va hacia donde vas a estar."""
    v = B.MICROBIOS[e.tipo].velocidad
    e.reloj -= dt
    if e.estado == "hincha":
        if e.reloj <= 0:
            giro = _angulo_a(e, _apuntar(e, mundo, _lejos(e, mundo) / B.GOTA_VELOCIDAD))
            for i in range(B.RACIMO_GOTAS):
                mundo.disparar(e.x, e.y, giro + math.tau * i / B.RACIMO_GOTAS, "pus")
            e.estado, e.reloj = "normal", B.RACIMO_DESCANSO
    elif not e.alerta:
        _pasear(e, mundo, dt, v)
    else:
        _avanzar(e, mundo, v, dt, 4)
        if e.reloj <= 0 and e.ve and _lejos(e, mundo) < B.GOTA_VELOCIDAD * B.GOTA_VIDA * 0.8:
            e.estado, e.reloj = "hincha", B.RACIMO_AVISO


def _helicobacter(e: Enemigo, mundo, dt: float) -> None:
    """Apunta hacia donde vas, tiembla y embiste en línea recta; después queda aturdido."""
    e.reloj -= dt
    if e.estado == "apunta":
        # Deja de corregir antes de salir: hay tiempo de apartarse.
        if e.reloj > B.TALADRO_AVISO * 0.35:
            e.rumbo = girar_hacia(e.rumbo, _angulo_a(e, _apuntar(e, mundo, e.reloj + _lejos(e, mundo) / B.TALADRO_VELOCIDAD)), 7 * dt)
        if e.reloj <= 0:
            e.estado, e.reloj = "embiste", B.TALADRO_DURACION
    elif e.estado == "embiste":
        if _andar(e, mundo, B.TALADRO_VELOCIDAD, dt) or e.reloj <= 0:
            e.estado, e.reloj = "aturdido", B.TALADRO_PAUSA
    elif e.estado == "aturdido":
        if e.reloj <= 0:
            e.estado, e.reloj = "normal", mundo.azar.uniform(0.2, 0.9)
    elif e.alerta:
        if e.ve and e.reloj <= 0:
            e.estado, e.reloj = "apunta", B.TALADRO_AVISO
        else:
            _avanzar(e, mundo, B.MICROBIOS[e.tipo].velocidad, dt, 5)
    else:
        _pasear(e, mundo, dt, B.MICROBIOS[e.tipo].velocidad)


def _agregatibacter(e: Enemigo, mundo, dt: float) -> None:
    """Guarda distancia y escupe grumos que caen por delante de ti: cortan el paso con charcos pegajosos."""
    v = B.MICROBIOS[e.tipo].velocidad
    e.reloj -= dt
    if e.estado == "carga":
        if e.reloj <= 0:
            mundo.escupir(e.x, e.y, *_apuntar(e, mundo, B.ESCUPE_VUELO))
            e.estado, e.reloj = "normal", B.ESCUPE_DESCANSO
    elif not e.alerta:
        _pasear(e, mundo, dt, v * 0.6)
    elif not e.ve:
        _avanzar(e, mundo, v, dt, 5)
    else:
        d = _lejos(e, mundo)
        meta = _hacia_jugador(e, mundo) + (math.pi if d < 120 else 0 if d > 185 else e.fase)
        e.rumbo = girar_hacia(e.rumbo, meta, 5 * dt)
        if _andar(e, mundo, v, dt) or abs(e.fase) != math.pi / 2:
            # Da vueltas alrededor y, contra un obstáculo, cambia de sentido.
            e.fase = -math.pi / 2 if e.fase == math.pi / 2 else math.pi / 2
        if e.reloj <= 0:
            e.estado, e.reloj = "carga", B.ESCUPE_AVISO


def _bacteriofago(e: Enemigo, mundo, dt: float) -> None:
    """Se agacha, salta hacia donde vas y al caer lanza cuatro agujas. Malherido, salta para alejarse."""
    radio = B.MICROBIOS[e.tipo].radio
    e.reloj -= dt
    if e.estado == "salta":
        t = 1 - max(0.0, e.reloj) / B.SALTO_VUELO
        e.x = e.origen[0] + (e.destino[0] - e.origen[0]) * t
        e.y = e.origen[1] + (e.destino[1] - e.origen[1]) * t
        e.altura = math.sin(math.pi * t) * 62
        if e.reloj <= 0:
            e.altura = 0.0
            for i in range(4):
                mundo.disparar(e.x, e.y, math.pi / 4 + math.pi / 2 * i, "aguja")
            e.estado, e.reloj = "normal", B.SALTO_DESCANSO
    elif e.estado == "agacha":
        if e.reloj <= 0:
            e.origen = (e.x, e.y)
            e.estado, e.reloj = "salta", B.SALTO_VUELO
    elif e.reloj <= 0:
        a, lejos = mundo.azar.uniform(-math.pi, math.pi), 60
        if e.huida > 0:
            a, lejos = _hacia_jugador(e, mundo) + math.pi, B.SALTO_ALCANCE
        elif e.alerta and e.ve:
            punto = _apuntar(e, mundo, B.SALTO_AVISO + B.SALTO_VUELO)
            a, lejos = _angulo_a(e, punto), min(B.SALTO_ALCANCE, math.dist(punto, (e.x, e.y)))
        elif e.alerta:
            a, lejos = _acercarse(e, mundo, dt), 96
        # Acorta el salto hasta caer en suelo libre y fuera de los santuarios.
        for parte in (1, 0.75, 0.5, 0.25, 0):
            x, y = e.x + math.cos(a) * lejos * parte, e.y + math.sin(a) * lejos * parte
            if not mundo.mapa.choca(x, y, radio) and not mundo.mapa.en_santuario(x, y, radio):
                break
        else:
            x, y = e.x, e.y
        e.rumbo, e.destino = a, (x, y)
        e.estado, e.reloj = "agacha", B.SALTO_AVISO


# --- Jefes ---

def _caminar_a(e: Enemigo, mundo, x: float, y: float, avance: float) -> float:
    """Avanza hacia un punto. Devuelve la distancia que faltaba."""
    d = math.hypot(x - e.x, y - e.y)
    if d > 0:
        e.rumbo = math.atan2(y - e.y, x - e.x)
        k = min(1.0, avance / d)
        e.x, e.y, _ = mundo.mapa.mover(e.x, e.y, (x - e.x) * k, (y - e.y) * k, B.JEFE_PASO)
    return d


def _seguir(e: Enemigo, mundo, v: float, dt: float) -> None:
    """Persigue por todo el mapa: rodea muros y zonas seguras."""
    if math.hypot(mundo.x - e.x, mundo.y - e.y) < 110 and mundo.mapa.visible(e.x, e.y, mundo.x, mundo.y):
        _caminar_a(e, mundo, mundo.x, mundo.y, v * dt)
        return
    e.paseo -= dt
    if e.paseo <= 0 or not e.ruta:
        e.paseo, e.ruta = 0.35, mundo.mapa.camino((e.x, e.y), (mundo.x, mundo.y), jefe=True)[1:]
    if e.ruta and _caminar_a(e, mundo, *e.ruta[0], v * dt) < 10:
        e.ruta.pop(0)


def _esperar_lejos(e: Enemigo, mundo, v: float, dt: float) -> bool:
    """Si el jugador está a salvo, retrocede: nunca acecha en la salida."""
    if not mundo.a_salvo:
        return False
    if math.hypot(mundo.x - e.x, mundo.y - e.y) < B.JEFE_ESPERA:
        a = _hacia_jugador(e, mundo) + math.pi
        _caminar_a(e, mundo, e.x + math.cos(a) * 50, e.y + math.sin(a) * 50, v * 0.7 * dt)
    return True


def _serpiente(e: Enemigo, mundo, dt: float) -> None:
    """Recorre exactamente el rastro del jugador y pasa sobre su propia cola sin detenerse. La cola no hiere."""
    v, rastro = B.JEFES[e.tipo].velocidad, mundo.rastro
    if _esperar_lejos(e, mundo, v, dt):
        e.paso = -1
    else:
        if e.paso < 0:
            # Se engancha al punto más cercano del rastro reciente y desde ahí lo recorre entero.
            i = min(range(max(0, len(rastro) - 60), len(rastro)), key=lambda i: math.dist(rastro[i], (e.x, e.y)), default=-1)
            e.paso = i if i >= 0 and math.dist(rastro[i], (e.x, e.y)) < 60 else -1
        if 0 <= e.paso < len(rastro) and math.dist(rastro[e.paso], (e.x, e.y)) < 60:
            if _caminar_a(e, mundo, *rastro[e.paso], v * dt) < 10:
                e.paso += 1
        else:
            e.paso = -1
            _seguir(e, mundo, v, dt)
    # El cuerpo pasa por donde pasó la cabeza, así los lazos conservan su forma.
    if not e.huella or math.dist(e.huella[-1], (e.x, e.y)) >= 3:
        e.huella.append((e.x, e.y))
        del e.huella[: -(B.SERPIENTE * B.SERPIENTE_PASO // 3 + 2)]
    salto = B.SERPIENTE_PASO // 3
    e.cuerpo = [list(e.huella[-1 - i * salto]) for i in range(1, B.SERPIENTE) if i * salto < len(e.huella)]


def _ameba(e: Enemigo, mundo, dt: float) -> None:
    """Más rápida que un lente. Si la encaran se encierra un momento: ni hiere ni la hieren, y luego tarda en poder repetirlo."""
    def encara(j) -> bool:
        dx, dy = e.x - j.x, e.y - j.y
        d = math.hypot(dx, dy) or 1.0
        return (
            not j.a_salvo and d < B.QUISTE_VISION
            and (dx * j.mira[0] + dy * j.mira[1]) / d > 0.5
            and mundo.mapa.visible(e.x, e.y, j.x, j.y)
        )

    # Son segundos reales: el reloj de los jefes corre más rápido con los días.
    dif, k = mundo.partida.dificultad, mundo.ritmo_jefes
    if e.estado == "quiste":
        e.reloj -= dt
        if e.reloj <= 0:
            e.estado, e.descanso = "normal", dif.segundos_sin_quiste * k
            mundo.anunciar("quiste", e, "¡Salió del quiste!")
    elif dif.segundos_quiste and e.descanso <= 0 and any(encara(j) for j in mundo.partida.en_pie()):
        e.estado, e.reloj = "quiste", dif.segundos_quiste * k
        mundo.anunciar("quiste", e, "¡Quiste! Los disparos rebotan")
    elif not _esperar_lejos(e, mundo, B.JEFES[e.tipo].velocidad, dt):
        _seguir(e, mundo, B.JEFES[e.tipo].velocidad, dt)


def _superfago(e: Enemigo, mundo, dt: float) -> None:
    """Salta por encima de todo y al caer lanza una onda que los obstáculos detienen."""
    e.reloj -= dt
    if e.estado == "salta":
        t = 1 - max(0.0, e.reloj) / B.MEGA_VUELO
        e.x = e.origen[0] + (e.destino[0] - e.origen[0]) * t
        e.y = e.origen[1] + (e.destino[1] - e.origen[1]) * t
        e.altura = math.sin(math.pi * t) * 90
        if e.reloj <= 0:
            e.altura = 0.0
            e.estado, e.reloj = "normal", B.MEGA_DESCANSO
            mundo.lanzar_onda(e.x, e.y)
    elif e.estado == "agacha":
        if e.reloj <= 0:
            e.origen = (e.x, e.y)
            e.estado, e.reloj = "salta", B.MEGA_VUELO
    elif e.reloj <= 0 and not mundo.a_salvo:
        ruta = mundo.mapa.camino((e.x, e.y), (mundo.x, mundo.y), jefe=True)[1:]
        cerca = [q for q in ruta if math.dist(q, (e.x, e.y)) <= B.MEGA_ALCANCE]
        x, y = cerca[-1] if cerca else (e.x, e.y)
        if mundo.mapa.choca(x, y, B.JEFE_PASO) or mundo.mapa.en_santuario(x, y, 18):
            x, y = cerca[-2] if len(cerca) > 1 else (e.x, e.y)
        e.destino, e.rumbo = (x, y), _hacia_jugador(e, mundo)
        e.estado, e.reloj = "agacha", B.MEGA_AVISO


ATAQUES = {
    "serpiente": _serpiente,
    "ameba": _ameba,
    "superfago": _superfago,
    "estreptococo": _estreptococo,
    "estafilococo": _estafilococo,
    "helicobacter": _helicobacter,
    "agregatibacter": _agregatibacter,
    "bacteriofago": _bacteriofago,
}


def actualizar(e: Enemigo, mundo, dt: float) -> None:
    if e.estado == "aviso":
        e.reloj -= dt
        if e.reloj <= 0:
            # Relojes desfasados para que no ataquen todos a la vez.
            e.estado, e.reloj = "normal", mundo.azar.uniform(0.3, 1.5)
        return
    if e.pausa > 0 and e.altura == 0:
        e.pausa -= dt
        return
    d, jefe = B.DEFS[e.tipo], e.tipo in B.JEFES
    e.ve = not mundo.a_salvo and _lejos(e, mundo) < d.vision and mundo.mapa.visible(e.x, e.y, mundo.x, mundo.y)
    if e.ve:
        if not e.alerta and not jefe:
            mundo.dar_alarma(e)
        e.memoria = B.MEMORIA
    else:
        e.memoria = 0.0 if mundo.a_salvo else max(0.0, e.memoria - dt)
    e.descanso, e.huida = e.descanso - dt, e.huida - dt
    if e.esquive > 0:
        # Salta a un lado para dejar pasar la bala.
        e.esquive -= dt
        e.x, e.y, _ = mundo.mapa.mover(e.x, e.y, math.cos(e.lado) * B.ESQUIVE_VELOCIDAD * dt, math.sin(e.lado) * B.ESQUIVE_VELOCIDAD * dt, d.radio)
    elif jefe or not _retirarse(e, mundo, dt):
        ATAQUES[e.tipo](e, mundo, dt)
    if e.altura == 0:
        _salir_de_santuarios(e, mundo, d.radio)
    arrastrar_cadena(e)


def _retirarse(e: Enemigo, mundo, dt: float) -> bool:
    """Malherido se aleja a cubrirse. Y si su presa está a salvo, no la espera en la salida ni se deja disparar gratis."""
    v = B.MICROBIOS[e.tipo].velocidad
    if e.estado != "normal" or not v:
        return False
    if e.huida > 0:
        p = mundo.mapa.siguiente(mundo.campo(), e.x, e.y, huir=True)
        a = _angulo_a(e, p) if p else _hacia_jugador(e, mundo) + math.pi
        v = max(v, 60) * B.HUIDA_RAPIDEZ
    elif mundo.a_salvo and _lejos(e, mundo) < B.ACECHO:
        a = _hacia_jugador(e, mundo) + math.pi
        e.hogar = (e.x, e.y)
    else:
        return False
    e.rumbo = girar_hacia(e.rumbo, a, 9 * dt)
    _andar(e, mundo, v, dt)
    return True


# Estados en que un microbio no puede esquivar: son el momento de dispararle.
OCUPADO = ("aviso", "tensa", "latigo", "hincha", "embiste", "aturdido", "carga", "agacha", "salta")


def esquivar(e: Enemigo, mundo, bala) -> None:
    """Decide una vez por bala si salta a un lado, hacia donde quede más lejos de su trayectoria."""
    v = math.hypot(bala.vx, bala.vy)
    ux, uy, dx, dy = bala.vx / v, bala.vy / v, e.x - bala.x, e.y - bala.y
    adelante, aparte = dx * ux + dy * uy, dy * ux - dx * uy
    if not 0 < adelante < B.ESQUIVE_VE or abs(aparte) > B.DEFS[e.tipo].radio + 12:
        return
    bala.vistos.add(e.id)
    dif = mundo.partida.dificultad
    if e.estado in OCUPADO or e.pausa > 0 or e.descanso > 0 or mundo.azar.random() >= dif.esquivar:
        return
    a = math.atan2(uy, ux) + (math.pi / 2 if aparte >= 0 else -math.pi / 2)
    if mundo.mapa.choca(e.x + math.cos(a) * 30, e.y + math.sin(a) * 30, B.DEFS[e.tipo].radio):
        a += math.pi
    e.esquive, e.lado, e.descanso = B.ESQUIVE_DURA, a, dif.segundos_entre_esquives


def _salir_de_santuarios(e: Enemigo, mundo, radio: float) -> None:
    if mundo.mapa.en_laboratorio(e.x, e.y, radio):
        # Vuelve por la puerta más cercana: arriba, a la izquierda o a la derecha.
        s = LABORATORIO
        dx, dy = min(
            ((0.0, s.y * T - radio - e.y), (s.x * T - radio - e.x, 0.0), ((s.x + s.ancho) * T + radio - e.x, 0.0)),
            key=lambda d: abs(d[0]) + abs(d[1]),
        )
        e.x, e.y = e.x + dx, e.y + dy
        if e.estado == "embiste":
            e.estado, e.reloj = "aturdido", B.TALADRO_PAUSA
    for sx, sy, r in mundo.mapa.santuarios_cerca(e.x, e.y):
        d = math.hypot(e.x - sx, e.y - sy)
        if 0 < d < r + radio:
            falta = r + radio - d
            e.x, e.y, _ = mundo.mapa.mover(e.x, e.y, (e.x - sx) / d * falta, (e.y - sy) / d * falta, radio)
            if e.estado == "embiste":
                e.estado, e.reloj = "aturdido", B.TALADRO_PAUSA
