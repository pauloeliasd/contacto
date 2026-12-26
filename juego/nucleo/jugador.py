"""Una gotita: lo que le pertenece a cada jugador. Las tareas, la solución y la mesa son de todos."""

from dataclasses import dataclass, field

from .medicina import Inventario
from .modelo import Hueco, Lente, Persona


@dataclass
class Jugador:
    numero: int
    nombre: str
    vida: float
    inventario: Inventario
    mano: Lente | None = None
    # De qué persona y de qué hueco salió el lente que lleva.
    origen: Persona | None = None
    hueco: Hueco | None = None
    # en_pie, caida (se la puede revivir) o fuera (hasta que gasten una vida en ella).
    estado: str = "en_pie"
    # Segundos que quedan para revivirla y avance de quien la ayuda, de 0 a 1.
    reloj: float = 0.0
    avance: float = 0.0
    # Votó por dormir o por seguir al día siguiente.
    listo: bool = False

    # --- En el mapa ---
    x: float = 0.0
    y: float = 0.0
    vx: float = 0.0
    vy: float = 0.0
    empuje: list[float] = field(default_factory=lambda: [0.0, 0.0])
    inmunidad: float = 0.0
    # Segundos para que el charco que pisa vuelva a herirla.
    acido: float = 0.0
    a_salvo: bool = True
    # Correr gasta la estamina, que va de 0 a 1.
    corriendo: bool = False
    agotada: bool = False
    estamina: float = 1.0
    limpiando: bool = False
    # Por donde pasó y hacia dónde mira: lo usan los jefes.
    rastro: list[tuple[float, float]] = field(default_factory=list)
    mira: tuple[float, float] = (0.0, 1.0)

    # --- Lo que pide su teclado ---
    direccion: tuple[float, float] = (0.0, 0.0)
    correr: bool = False
    limpia: bool = False
    ayuda: bool = False
    # Mantiene el clic.
    dispara: bool = False
    # Ángulo hacia el mouse, segundos que sigue valiendo un clic pendiente y segundos para el próximo disparo.
    apunta: float = 0.0
    gatillo: float = 0.0
    recarga: float = 0.0

    # --- Cooperativo: cada computador mueve su propia gotita ---
    # Si la mueve otro computador: dónde dice estar y hace cuánto no se sabe de ella.
    remoto: bool = False
    destino: tuple[float, float] = (0.0, 0.0)
    silencio: float = 0.0
    # Cuentan las veces que el juego la cambió de lugar y las que la empujó, para que su computador se entere.
    lugar: int = 0
    empujones: int = 0

    @property
    def en_pie(self) -> bool:
        return self.estado == "en_pie"

    def ubicar(self, x: float, y: float) -> None:
        """Empieza el día, o entra a uno ya empezado."""
        self.x, self.y = self.destino = x, y
        self.lugar += 1
        self.dispara, self.gatillo, self.recarga, self.silencio = False, 0.0, 0.0, 0.0
        self.vx = self.vy = self.inmunidad = 0.0
        self.empuje, self.direccion, self.mira = [0.0, 0.0], (0.0, 0.0), (0.0, 1.0)
        self.corriendo = self.agotada = self.correr = self.limpia = self.limpiando = self.ayuda = False
        self.estamina, self.a_salvo, self.rastro = 1.0, True, []


def del_activo(*campos: str):
    """Decorador: los campos se leen y escriben en el jugador en turno (`self.activo`).

    Así las reglas hablan de «la gotita» sin importar cuántas haya.
    """
    def aplicar(clase):
        for campo in campos:
            setattr(clase, campo, property(
                lambda self, c=campo: getattr(self.activo, c), lambda self, valor, c=campo: setattr(self.activo, c, valor)
            ))
        return clase
    return aplicar


class Turno:
    """`with partida.turno(jugador):` aplica las reglas en nombre de ese jugador."""

    __slots__ = ("partida", "jugador", "antes")

    def __init__(self, partida, jugador: Jugador) -> None:
        self.partida, self.jugador = partida, jugador

    def __enter__(self) -> Jugador:
        self.antes, self.partida.activo = self.partida.activo, self.jugador
        return self.jugador

    def __exit__(self, *_) -> None:
        self.partida.activo = self.antes
