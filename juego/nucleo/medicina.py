"""Químicos, recetas, enfermedades e inventario.

Las recetas simplifican fórmulas reales; las fuentes están en DECISIONES.md. Es un juego: no sirve como guía médica.
"""

from collections import Counter
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Quimico:
    nombre: str
    sigla: str
    funcion: str


QUIMICOS = {
    "phmb": Quimico("PHMB", "PHMB", "Desinfectante: mata bacterias y amebas"),
    "borico": Quimico("Ácido bórico", "BOR", "Mantiene estable el pH"),
    "sal": Quimico("Cloruro de sodio", "NACL", "Iguala la sal de la lágrima: no arde"),
    "edta": Quimico("EDTA", "EDTA", "Atrapa metales y ayuda al conservante"),
    "benzalconio": Quimico("Benzalconio", "BAK", "Conservante de los colirios"),
    "polimixina": Quimico("Polimixina B", "POL", "Antibiótico suave para la conjuntiva"),
    "ciprofloxacino": Quimico("Ciprofloxacino", "CIP", "Antibiótico para la córnea"),
    "ganciclovir": Quimico("Ganciclovir", "GCV", "Antiviral: frena la copia del virus"),
    "natamicina": Quimico("Natamicina", "NAT", "Antifúngico"),
    "clorhexidina": Quimico("Clorhexidina", "CLX", "Antiséptico contra las amebas"),
    "mucina": Quimico("Mucina", "MUC", "Da cuerpo a la lágrima: con tres se hace una vida"),
}

# Qué suelta cada microbio al morir, además de mucina. Los jefes sueltan varios de una vez.
BOTIN = {
    "estreptococo": ("sal", "phmb"),
    "estafilococo": ("borico", "polimixina"),
    "helicobacter": ("ciprofloxacino", "edta"),
    "agregatibacter": ("clorhexidina", "benzalconio"),
    "bacteriofago": ("ganciclovir", "natamicina"),
    "serpiente": ("ciprofloxacino", "polimixina", "sal", "borico"),
    "ameba": ("phmb", "clorhexidina", "sal", "edta"),
    "superfago": ("ganciclovir", "natamicina", "benzalconio", "edta"),
}


def quien_suelta(quimico: str) -> list[str]:
    """Microbios que dejan ese químico. La mucina la dejan todos."""
    return [m for m, q in BOTIN.items() if quimico in q or quimico == "mucina"]


@dataclass(frozen=True)
class Receta:
    nombre: str
    uso: str
    quimicos: tuple[str, ...]


# Cada colirio tiene una versión fuerte, más exigente, para los casos graves.
RECETAS = {
    "solucion": Receta("Solución limpiadora", "Llena la botella para limpiar lentes y estuches", ("phmb", "borico", "sal")),
    "conjuntival": Receta("Conjuntival", "Conjuntivitis leve o moderada", ("polimixina", "borico", "sal")),
    "conjuntival_f": Receta("Conjuntival fuerte", "Conjuntivitis de cualquier gravedad", ("polimixina", "polimixina", "borico", "sal", "edta")),
    "antibiotico": Receta("Antibiótico", "Queratitis bacteriana leve o moderada", ("ciprofloxacino", "edta", "benzalconio")),
    "antibiotico_f": Receta("Antibiótico fuerte", "Queratitis bacteriana de cualquier gravedad", ("ciprofloxacino", "ciprofloxacino", "edta", "benzalconio", "sal")),
    "antiviral": Receta("Antiviral", "Queratitis viral leve o moderada", ("ganciclovir", "borico", "benzalconio")),
    "antiviral_f": Receta("Antiviral fuerte", "Queratitis viral de cualquier gravedad", ("ganciclovir", "ganciclovir", "borico", "benzalconio", "edta")),
    "antifungico": Receta("Antifúngico", "Queratitis por hongos leve o moderada", ("natamicina", "natamicina", "benzalconio")),
    "antifungico_f": Receta("Antifúngico fuerte", "Queratitis por hongos de cualquier gravedad", ("natamicina", "natamicina", "natamicina", "benzalconio", "edta")),
    "antiamebiano": Receta("Antiamebiano", "Queratitis por ameba leve o moderada", ("phmb", "clorhexidina", "sal")),
    "antiamebiano_f": Receta("Antiamebiano fuerte", "Queratitis por ameba de cualquier gravedad", ("phmb", "phmb", "clorhexidina", "clorhexidina", "sal")),
    "vida": Receta("Vida", "Cura a tu gotita o trae de vuelta a un compañero", ("mucina", "mucina", "mucina")),
}


def nombre_de(item: str) -> str:
    return (QUIMICOS.get(item) or RECETAS[item]).nombre


# --- Enfermedades ---

NIVELES = ("Leve", "Moderada", "Grave", "Crítica")
# Desde este nivel hace falta la versión fuerte del colirio.
FUERTE_DESDE = 3


@dataclass(frozen=True)
class TipoEnfermedad:
    nombre: str
    remedio: str
    origen: str
    que_es: str
    # Un cuadro por nivel de gravedad.
    sintomas: tuple[str, str, str, str]


ENFERMEDADES = {
    "conjuntivitis": TipoEnfermedad(
        "Conjuntivitis", "conjuntival", "Lentes golpeados por estafilococos",
        "Infección de la membrana que cubre lo blanco del ojo. Es la más común.",
        ("Ojo rosado y lagrimeo", "Lagañas que pegan los párpados", "Párpados hinchados que casi no abren", "La infección avanza hacia la córnea"),
    ),
    "bacteria": TipoEnfermedad(
        "Queratitis bacteriana", "antibiotico", "Lentes golpeados por estreptococos o helicobacter",
        "Infección de la córnea, la ventana transparente del ojo. Es la que más rápido daña.",
        ("Ojo rojo, lagrimeo y lagañas", "Dolor, pus y párpados hinchados", "Úlcera en la córnea y pus dentro del ojo", "La córnea se deshace"),
    ),
    "virus": TipoEnfermedad(
        "Queratitis viral", "antiviral", "Lentes golpeados por bacteriófagos o por la onda del Superfago",
        "Un virus se copia en la superficie de la córnea y la marca con ramas finas.",
        ("Ardor y molestia con la luz", "Ampollas en el párpado y visión borrosa", "Úlcera con forma de ramas en la córnea", "Las ramas cubren toda la córnea"),
    ),
    "ameba": TipoEnfermedad(
        "Queratitis por ameba", "antiamebiano", "Lentes golpeados por la ameba jefe, por aggregatibacter o por sus charcos",
        "Un parásito del agua que se alimenta de biopelículas y come la córnea. Duele mucho.",
        ("Molestia y visión borrosa", "Dolor mucho mayor de lo que se ve", "Anillo blanco en la córnea", "Córnea opaca, a punto de perforarse"),
    ),
    "hongo": TipoEnfermedad(
        "Queratitis por hongos", "antifungico", "Lentes sucios que pasan la noche en un estuche sucio",
        "El moho crece hacia dentro de la córnea. Avanza lento, pero cuesta sacarlo.",
        ("Sensación de arenilla", "Mancha blanca de bordes plumosos", "Manchas satélite alrededor", "El hongo invade todo el ojo"),
    ),
}


@dataclass
class Enfermedad:
    tipo: str
    nivel: int = 1  # de 1 (leve) a 4 (crítica)
    # Dosis que faltan para curarla.
    dosis: int = 1

    @property
    def datos(self) -> TipoEnfermedad:
        return ENFERMEDADES[self.tipo]

    @property
    def remedio(self) -> str:
        """El colirio que hace falta ahora."""
        return self.datos.remedio + ("_f" if self.nivel >= FUERTE_DESDE else "")

    def sirve(self, medicamento: str) -> bool:
        """El fuerte sirve siempre; el normal, solo para los casos leves y moderados."""
        return medicamento in (self.remedio, self.datos.remedio + "_f")

    def en(self, items) -> str | None:
        """Cuál de esos medicamentos conviene darle: primero el más barato."""
        return next((m for m in (self.remedio, self.datos.remedio + "_f") if m in items), None)


# --- Inventario ---

@dataclass
class Inventario:
    """Cada espacio guarda varias cosas iguales, hasta `por_espacio`. Las posiciones se refieren a espacios."""

    espacios: int
    por_espacio: int = 1
    items: list[str] = field(default_factory=list)
    elegido: int = 0

    def pilas(self, items: list[str] | None = None) -> list[tuple[str, int]]:
        """Qué hay en cada espacio y cuánto, en el orden en que se recogió."""
        cuentas = Counter(self.items if items is None else items)
        return [(q, min(self.por_espacio, n - k)) for q, n in cuentas.items() for k in range(0, n, self.por_espacio)]

    def cabe(self, item: str) -> bool:
        return len(self.pilas([*self.items, item])) <= self.espacios

    def agregar(self, item: str) -> bool:
        if not self.cabe(item):
            return False
        self.items.append(item)
        return True

    def _acomodar(self) -> None:
        self.elegido = max(0, min(self.elegido, len(self.pilas()) - 1))

    def quitar(self, espacio: int) -> str:
        item = self.pilas()[espacio][0]
        self.sacar(item)
        return item

    def sacar(self, item: str) -> None:
        """Quita uno. Si era el último de su clase, los demás espacios se corren."""
        # El último: así las cosas conservan el orden en que aparecieron.
        del self.items[len(self.items) - 1 - self.items[::-1].index(item)]
        self._acomodar()

    def actual(self) -> str | None:
        pilas = self.pilas()
        return pilas[self.elegido][0] if self.elegido < len(pilas) else None


# Químicos que caben en la mezcla: las recetas llevan de tres a cinco.
MEZCLA = 5
MEZCLA_MINIMA = 3


def receta_de(mezcla: list[str]) -> str | None:
    """Receta que se obtiene con esos químicos, en cualquier orden."""
    return next((clave for clave, r in RECETAS.items() if Counter(r.quimicos) == Counter(mezcla)), None)


@dataclass
class Mesa:
    """Mesa de trabajo del laboratorio. Es de todos: cualquiera puede usar el estante, la mezcla o lo que quedó listo."""

    estante: Counter = field(default_factory=Counter)
    mezcla: list[str] = field(default_factory=list)
    encargo: str | None = None
    # Segundos que faltan para que la mezcla esté lista.
    falta: float = 0.0

    @property
    def listo(self) -> bool:
        return self.encargo is not None and self.falta <= 0

    def _entra(self, destino: str, item: str, inventario: Inventario) -> bool:
        if destino == "inventario":
            return inventario.agregar(item)
        if item not in QUIMICOS:
            return False
        if destino == "estante":
            self.estante[item] += 1
            return True
        if len(self.mezcla) >= MEZCLA:
            return False
        self.mezcla.append(item)
        return True

    def mover(self, inventario: Inventario, origen: str, cual, destino: str) -> bool:
        """Pasa un químico entre inventario, mezcla y estante. `cual` es el espacio, la posición en la mezcla o, en el estante, la clave."""
        if origen == destino:
            return False
        if origen == "estante":
            if self.estante[cual] < 1 or not self._entra(destino, cual, inventario):
                return False
            self.estante[cual] -= 1
            return True
        hay = [q for q, _ in inventario.pilas()] if origen == "inventario" else self.mezcla
        if cual >= len(hay) or not self._entra(destino, hay[cual], inventario):
            return False
        if origen == "inventario":
            inventario.quitar(cual)
        else:
            self.mezcla.pop(cual)
        return True

    def guardar_todo(self, inventario: Inventario) -> int:
        """Deja en el estante todos los químicos del inventario. Los medicamentos se quedan."""
        quimicos = [i for i in inventario.items if i in QUIMICOS]
        for q in quimicos:
            inventario.sacar(q)
            self.estante[q] += 1
        return len(quimicos)

    def vaciar(self, inventario: Inventario) -> None:
        """Devuelve la mezcla al inventario y, si no cabe, al estante."""
        while self.mezcla:
            if not self.mover(inventario, "mezcla", 0, "inventario"):
                self.mover(inventario, "mezcla", 0, "estante")

    def mezclar(self, segundos: float) -> str | None:
        """Prepara lo que hay en la mezcla. Si no es una receta, no gasta nada."""
        receta = receta_de(self.mezcla)
        if self.encargo or receta is None:
            return None
        self.mezcla.clear()
        self.encargo, self.falta = receta, segundos
        return receta
