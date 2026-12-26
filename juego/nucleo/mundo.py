"""La acción de una jornada: jugador, bacterias, disparos y objetos del mapa."""

import math
from dataclasses import dataclass, field

from .. import balance as B
from . import enemigos as E
from .boris import Boris
from .mapa import COFRE_FRENTE, MESA_FRENTE, INICIO, SALAS, T, Mapa
from .jugador import Jugador, del_activo
from .medicina import BOTIN, QUIMICOS, nombre_de, quien_suelta
from .modelo import LADOS, Hueco, Persona
from .partida import Partida


@dataclass
class Gota:
    x: float
    y: float
    vx: float
    vy: float
    vida: float
    tipo: str


@dataclass
class Bala:
    """Disparo de una gotita. `de` es su número."""

    x: float
    y: float
    vx: float
    vy: float
    vida: float
    de: int
    # Microbios que ya decidieron si la esquivan.
    vistos: set = field(default_factory=set)


@dataclass
class Escupitajo:
    origen: tuple[float, float]
    destino: tuple[float, float]
    t: float = 0.0


@dataclass
class Charco:
    x: float
    y: float
    vida: float


@dataclass
class Onda:
    """Anillo del Superfago. `alcances` guarda hasta dónde llega cada rayo antes de un obstáculo."""

    x: float
    y: float
    alcances: list[float]
    r: float = 14.0


@dataclass
class Objeto:
    tipo: str  # un químico, un medicamento o una vida
    x: float
    y: float
    # Recién soltado: quien lo dejó no lo recoge hasta alejarse.
    suelto: bool = False
    de: int = 0


@dataclass(frozen=True)
class Evento:
    # toque, rechazo, tomado, dejado, atendida, derrota, estallido, recogido, jefe, quiste, aviso, curado,
    # caida, revivida, noticia, disparo, chispa (choca con algo), impacto, muerto, sanado
    tipo: str
    x: float
    y: float
    texto: str = ""
    # Número del jugador al que le pasó.
    quien: int = 0


@dataclass(frozen=True)
class Opcion:
    """Lo que hace el botón de usar en este momento."""

    accion: str  # tomar, dejar, curar, mesa, recoger, hablar, revivir, guardar_vidas, tomar_vida, traer
    texto: str
    persona: Persona | None = None
    hueco: Hueco | None = None
    amigo: Jugador | None = None
    x: float = 0.0
    y: float = 0.0


def por_jugadores(dificultad: B.Dificultad, jugadores: int) -> float:
    return 1 + dificultad.mobs_por_companero * (jugadores - 1)


def cantidad(dia: int, dificultad: B.Dificultad, jugadores: int = 1) -> int:
    n = min(dificultad.mobs_maximo, dificultad.mobs_dia_1 + (dia - 1) * dificultad.mobs_por_dia)
    return round(n * por_jugadores(dificultad, jugadores) * (B.JEFE_CANTIDAD if jefes_del_dia(dia, dificultad) else 1))


def jefes_del_dia(dia: int, dificultad: B.Dificultad) -> list[str]:
    """Se turnan. Más adelante llegan de a dos."""
    vuelta, resto = divmod(dia - dificultad.jefe_desde, dificultad.jefe_cada)
    if vuelta < 0 or resto:
        return []
    tipos = list(B.JEFES)
    return [tipos[(vuelta + i) % len(tipos)] for i in range(2 if dia >= B.JEFES_DOBLES else 1)]


def ritmo(dia: int, por_dia: float, tope: float) -> float:
    return min(tope, 1 + (dia - 1) * por_dia)


def tipos_del_dia(dia: int) -> list[str]:
    return [t for t, d in B.MICROBIOS.items() if d.desde_dia <= dia]


# Enfermedad que causa el lente golpeado por cada microbio.
FOCOS = {
    "estreptococo": "bacteria", "estafilococo": "conjuntivitis", "helicobacter": "bacteria", "agregatibacter": "ameba", "bacteriofago": "virus",
    "serpiente": "bacteria", "ameba": "ameba", "superfago": "virus",
}
# Dónde aparece cada jugador al empezar el día, respecto de INICIO.
LUGARES = ((0, 0), (30, 0), (-30, 0), (15, 28), (-15, 28))


@del_activo(
    "x", "y", "vx", "vy", "direccion", "empuje", "inmunidad", "correr", "corriendo", "agotada", "estamina", "a_salvo", "rastro", "mira",
)
class Mundo:
    def __init__(self, partida: Partida, mapa: Mapa) -> None:
        self.partida = partida
        self.mapa = mapa
        self.azar = partida.azar
        for i, j in enumerate(partida.jugadores):
            j.ubicar(INICIO[0] + LUGARES[i][0], INICIO[1] + LUGARES[i][1])
        self.enemigos: list[E.Enemigo] = []
        self.gotas: list[Gota] = []
        self.balas: list[Bala] = []
        # Segundos que faltan para que llegue el reemplazo de cada microbio muerto.
        self._reemplazos: list[float] = []
        self.escupitajos: list[Escupitajo] = []
        self.charcos: list[Charco] = []
        self.eventos: list[Evento] = []
        self._sobrante = 0.0
        self._reloj_extra = float(B.EXTRA_CADA)
        self._extras = 0
        self.objetos: list[Objeto] = []
        self.boris = Boris(partida.dia)
        self.ondas: list[Onda] = []
        self.ajustar()
        dif = partida.dificultad
        self.jefes = jefes_del_dia(partida.dia, dif)
        self._reloj_jefe = float(B.JEFE_LLEGA)
        # Camino hasta cada jugador, según la casilla en que está, y relojes de lo que se revisa cada tanto.
        self._campos: dict = {}
        self._reloj_reparto, self._reloj_faltantes, self._turno = 0.0, 0.0, 0
        self._iniciales = cantidad(partida.dia, dif, len(partida.jugadores))
        tipos = tipos_del_dia(partida.dia)
        # Reparto parejo: se recorren las salas y los tipos por turnos.
        for i in range(self._iniciales):
            self._aparecer(tipos[i % len(tipos)], SALAS[i * 5 % len(SALAS)], B.APARICION_LEJOS_INICIO)
        novedades = self._novedades()
        if novedades:
            self._evento("noticia", self.x, self.y, novedades)

    def _novedades(self) -> str:
        """Quién llegó hoy y quién amaneció enfermo."""
        p, partes = self.partida, []
        for quienes, uno, varios in (
            ([q for q in p.personas if q.llegada == p.dia], "Llegó", "Llegaron"),
            ([q for q in p.personas if q.enfermedad], "Infección:", "Infección:"),
        ):
            if quienes:
                nombres = [q.nombre for q in quienes[:2]] + ([f"{len(quienes) - 2} más"] if len(quienes) > 2 else [])
                partes.append(f"{uno if len(quienes) == 1 else varios} {', '.join(nombres)}")
        return "  ·  ".join(partes)

    def ajustar(self) -> None:
        """Calcula lo que depende de los parámetros. Se repite si cambian durante el día."""
        dif, dia = self.partida.dificultad, self.partida.dia
        aumento = ritmo(dia, dif.rapidez_por_dia, B.RITMO_MICROBIOS_TOPE)
        self.ritmo, self.ritmo_jefes = aumento * dif.rapidez_mobs, aumento * dif.rapidez_jefes
        self.ritmo_gotita = ritmo(dia, B.RITMO_GOTITA, B.RITMO_GOTITA_TOPE)

    def ajustar_cantidad(self) -> None:
        """Suma o quita microbios si cambió cuántos corresponden a hoy."""
        antes, self._iniciales = self._iniciales, cantidad(self.partida.dia, self.partida.dificultad, len(self.partida.jugadores))
        for _ in range(self._iniciales - antes):
            self._aparecer(self._tipo_nuevo(), self._sala_cercana(), B.APARICION_LEJOS)
        for _ in range(antes - self._iniciales):
            comunes = [e for e in self.enemigos if e.tipo not in B.JEFES]
            if self._reemplazos:
                self._reemplazos.pop()
            elif comunes:
                # Se va el más lejano.
                self.enemigos.remove(max(comunes, key=lambda e: math.dist((e.x, e.y), (self.x, self.y))))

    @property
    def activo(self) -> Jugador:
        return self.partida.activo

    def _evento(self, tipo: str, x: float, y: float, texto: str = "") -> None:
        self.eventos.append(Evento(tipo, x, y, texto, self.activo.numero))

    # --- Jugadores ---

    def entrar(self, j: Jugador) -> None:
        """Se suma a un día ya empezado."""
        j.ubicar(*INICIO)
        j.inmunidad = B.REVIVIR_INMUNIDAD
        with self.partida.turno(j):
            self._evento("noticia", j.x, j.y, f"{j.nombre} se unió")

    def salir(self, j: Jugador) -> None:
        """Se desconectó: lo que llevaba queda en el mapa o, si el día ya terminó, se lo quedan sus compañeros."""
        if self.partida.fase == "resumen":
            otros = [q for q in self.partida.jugadores if q is not j]
            for item in j.inventario.items:
                any(q.inventario.agregar(item) for q in otros)
            j.inventario.items.clear()
        self._soltar_todo(j)
        with self.partida.turno(j):
            self._evento("noticia", j.x, j.y, f"{j.nombre} se desconectó")
        self.partida.quitar_jugador(j)

    def _soltar_todo(self, j: Jugador) -> None:
        self.partida.devolver_lente(j)
        self._esparcir(j.inventario.items, j.x, j.y)
        j.inventario.items.clear()
        j.inventario.elegido = 0

    def _esparcir(self, items: list[str], x: float, y: float) -> None:
        """Deja cosas en el suelo, repartidas en anillos para que se vean todas."""
        for i, item in enumerate(items):
            a, r = math.tau * i / len(items), 0 if len(items) == 1 else 22 + 15 * (i % (1 + len(items) // 9))
            self.objetos.append(Objeto(item, *self.mapa.mover(x, y, math.cos(a) * r, math.sin(a) * r, 4)[:2]))

    def _auxiliar(self, dt: float) -> None:
        """Cuenta atrás de las gotitas caídas. Se detiene mientras alguien las revive."""
        for j in self.partida.jugadores:
            if j.estado != "caida":
                continue
            ayudan = [a for a in self.partida.en_pie() if a.ayuda and math.dist((a.x, a.y), (j.x, j.y)) < B.ALCANCE_REVIVIR]
            if ayudan:
                j.avance += dt * len(ayudan) / self.partida.dificultad.segundos_reviviendo
                if j.avance >= 1:
                    self.partida.revivir(j)
                    j.inmunidad = B.REVIVIR_INMUNIDAD
                    with self.partida.turno(j):
                        self._evento("revivida", j.x, j.y, f"{ayudan[0].nombre} revivió a {j.nombre}")
                continue
            j.avance, j.reloj = 0.0, j.reloj - dt
            if j.reloj <= 0:
                j.estado = "fuera"
                self._soltar_todo(j)
                with self.partida.turno(j):
                    self._evento("noticia", j.x, j.y, f"{j.nombre} se secó: usa una vida en el cofre" if not self.partida.dificultad.revive_al_dormir else f"{j.nombre} se secó: vuelve mañana")

    def _caida_cerca(self) -> Jugador | None:
        cerca = [j for j in self.partida.jugadores if j.estado == "caida" and math.dist((j.x, j.y), (self.x, self.y)) < B.ALCANCE_REVIVIR]
        return min(cerca, key=lambda j: math.dist((j.x, j.y), (self.x, self.y)), default=None)

    def opcion(self) -> Opcion | None:
        p = self.partida
        if not self.activo.en_pie:
            return None
        amigo = self._caida_cerca()
        if amigo:
            return Opcion("revivir", f"revivir a {amigo.nombre}", amigo=amigo, x=amigo.x, y=amigo.y)
        especial = self._opcion_cofre() or self._opcion_mesa() or (None if p.mano else self._opcion_curar())
        if especial:
            return especial
        mejor, menor = None, float(B.ALCANCE_USO)
        for persona in p.personas:
            for h in (*persona.ojos.values(), *persona.estuche.values()):
                o = self._opcion_hueco(persona, h)
                if o and math.dist((self.x, self.y), (o.x, o.y)) < menor:
                    mejor, menor = o, math.dist((self.x, self.y), (o.x, o.y))
        return mejor

    def _opcion_hueco(self, persona: Persona, h: Hueco) -> Opcion | None:
        """Tomar o dejar un lente ahí, sin mirar la distancia."""
        p = self.partida
        if h.tipo == "ojo" and not persona.presente or p.mano is None and not p.puede_tomar(persona, h):
            return None
        monumento = (self.mapa.ojos if h.tipo == "ojo" else self.mapa.estuches)[persona.puesto]
        donde = f"Ojo {h.lado}" if h.tipo == "ojo" else f"Lado {'I' if h.lado == 'izquierdo' else 'D'}"
        accion, verbo = ("dejar", "Dejar en") if p.mano else ("tomar", "Sacar de")
        x, y = monumento.hueco(h.lado)
        return Opcion(accion, f"{verbo} {donde} de {persona.nombre} ({h.receta})", persona, h, x=x, y=y)

    def buscar(self, accion: str, puesto: int | None, tipo: str | None, lado: str | None) -> Opcion | None:
        """La opción que pidió un jugador, si todavía se puede: otro pudo adelantarse."""
        if tipo is None:
            o = self.opcion()
            return o if o and o.accion == accion and (o.persona.puesto if o.persona else None) == puesto else None
        if puesto is None or not 0 <= puesto < len(self.partida.personas) or tipo not in ("ojo", "estuche") or lado not in LADOS:
            return None
        persona = self.partida.personas[puesto]
        o = self._opcion_hueco(persona, (persona.ojos if tipo == "ojo" else persona.estuche)[lado])
        # Con algo de holgura: por la red, la posición llega un poco después.
        return o if o and o.accion == accion and math.dist((self.x, self.y), (o.x, o.y)) < B.ALCANCE_USO * 1.5 else None

    def _opcion_cofre(self) -> Opcion | None:
        """El cofre de vidas: trae a quien quedó fuera, guarda las vidas que se llevan o entrega una."""
        p, (x, y) = self.partida, COFRE_FRENTE
        if math.dist((self.x, self.y), (x, y)) > B.ALCANCE_COFRE:
            return None
        mias = p.inventario.items.count("vida")
        if p.fuera() and (mias or p.cofre):
            amigo = p.fuera()[0]
            return Opcion("traer", f"Traer de vuelta a {amigo.nombre}: gasta 1 vida", amigo=amigo, x=x, y=y)
        if mias:
            return Opcion("guardar_vidas", f"Guardar {'tu vida' if mias == 1 else f'tus {mias} vidas'} en el cofre", x=x, y=y)
        return Opcion("tomar_vida", f"Sacar una vida del cofre (hay {p.cofre})", x=x, y=y)

    def _opcion_mesa(self) -> Opcion | None:
        """La mesa de trabajo o Boris, donde sea que esté."""
        en_mesa = math.dist((self.x, self.y), MESA_FRENTE) <= B.ALCANCE_MESA
        lugar = MESA_FRENTE if en_mesa else (self.boris.x, self.boris.y)
        if not en_mesa and math.dist((self.x, self.y), lugar) > B.ALCANCE_HABLAR:
            return None
        mesa = self.partida.mesa
        if mesa.listo:
            return Opcion("recoger", f"Recoger: {nombre_de(mesa.encargo)}", x=lugar[0], y=lugar[1])
        if en_mesa:
            return Opcion("mesa", "Usar la mesa de trabajo", x=lugar[0], y=lugar[1])
        return Opcion("hablar" if mesa.encargo else "mesa", "Hablar con Boris", x=lugar[0], y=lugar[1])

    def consejo(self) -> str | None:
        """Lo que Boris recomienda ahora, sin decir la fórmula."""
        p = self.partida
        if p.mesa.encargo:
            return "Estoy en eso. Dame un momento."
        enfermos = [q for q in p.personas if q.enfermedad]
        if enfermos:
            q = max(enfermos, key=lambda q: q.enfermedad.nivel)
            return f"{q.nombre} tiene {q.enfermedad.datos.nombre.lower()}. Busca su remedio en el recetario."
        if p.quedan_soluciones():
            return f"Hoy alcanza para {p.ml_de_hoy():.0f} ml de solución. Úsala donde más haga falta."
        return None

    def _paciente_cerca(self) -> Persona | None:
        cerca = [q for q in self.partida.personas if math.dist((self.x, self.y), self.mapa.ojos[q.puesto].frente) < B.ALCANCE_CURAR]
        return cerca[0] if cerca else None

    def _opcion_curar(self) -> Opcion | None:
        q = self._paciente_cerca()
        remedio = q.enfermedad.en(self.partida.inventario.items) if q and q.enfermedad else None
        if remedio is None:
            return None
        x, y = self.mapa.ojos[q.puesto].frente
        return Opcion("curar", f"Dar {nombre_de(remedio).lower()} a {q.nombre}", q, x=x, y=y)

    # --- Inventario ---

    def avisar(self, texto: str) -> None:
        self._evento("aviso", self.x, self.y, texto)

    def companero_cerca(self) -> Jugador | None:
        cerca = [j for j in self.partida.en_pie() if j is not self.activo and math.dist((j.x, j.y), (self.x, self.y)) < B.ALCANCE_DAR]
        return min(cerca, key=lambda j: math.dist((j.x, j.y), (self.x, self.y)), default=None)

    def usar_item(self) -> None:
        """Usa lo elegido: la solución llena la botella y el medicamento cura a quien esté cerca."""
        p, inv = self.partida, self.partida.inventario
        item = inv.actual()
        if item is None:
            self.avisar("Inventario vacío")
        elif item in QUIMICOS:
            self.avisar("Mézclalo en el laboratorio de Boris")
        elif item == "solucion":
            antes = p.frasco
            if p.llenar():
                inv.quitar(inv.elegido)
                self._evento("recogido", self.x, self.y, f"+{p.frasco - antes:.0f} ml")
            else:
                self.avisar("La botella está llena")
        elif item == "vida":
            if p.usar_vida():
                inv.quitar(inv.elegido)
                self._evento("sanado", self.x, self.y, f"+{p.dificultad.puntos_por_vida:g} vida")
            else:
                self.avisar("Ya tienes la vida completa")
        else:
            q = self._paciente_cerca()
            if q is None:
                self.avisar("Acércate a un paciente enfermo")
            elif p.curar(q, item):
                inv.quitar(inv.elegido)
                self._anunciar_cura(q)
            else:
                self.avisar(f"Necesita {nombre_de(q.enfermedad.remedio).lower()}" if q.enfermedad else f"{q.nombre} está sano")

    def _anunciar_cura(self, q: Persona) -> None:
        x, y = self.mapa.ojos[q.puesto].frente
        self._evento("curado", x, y, f"{q.nombre}: mejor, faltan {q.enfermedad.dosis} dosis" if q.enfermedad and q.enfermedad.dosis > 1 else f"{q.nombre}: mejor, falta 1 dosis" if q.enfermedad else f"¡{q.nombre} se curó!")

    def dar_item(self) -> None:
        """Entrega lo elegido al compañero cercano. Si no hay nadie, lo deja en el suelo."""
        inv, c = self.partida.inventario, self.companero_cerca()
        item = inv.actual()
        if item is None:
            self.avisar("Inventario vacío")
        elif c is None:
            self.objetos.append(Objeto(inv.quitar(inv.elegido), self.x, self.y, suelto=True, de=self.activo.numero))
        elif c.inventario.agregar(item):
            inv.quitar(inv.elegido)
            self.avisar(f"{nombre_de(item)} para {c.nombre}")
            with self.partida.turno(c):
                self.avisar(f"Recibiste {nombre_de(item).lower()}")
        else:
            self.avisar(f"{c.nombre} no tiene espacio")

    def mezclar(self) -> str | None:
        """Boris prepara lo que hay en la mezcla, si es una receta."""
        receta = self.partida.preparar()
        if receta:
            self.boris.decir(f"¡Eso! Sale {nombre_de(receta).lower()}")
        return receta

    def lavamanos(self) -> int | None:
        """Puesto del lavamanos en cuya zona segura está el jugador."""
        for m in self.mapa.estuches:
            if math.hypot(self.x - m.frente[0], self.y - m.frente[1]) < B.SANTUARIO:
                return m.puesto
        return None

    def _dueno(self) -> Persona | None:
        i = self.lavamanos()
        return self.partida.personas[i] if i is not None and i < len(self.partida.personas) else None

    def limpieza(self) -> tuple[str, bool] | None:
        """Texto del botón de limpiar y si sirve ahora. None lejos de un lavamanos."""
        if self.lavamanos() is None:
            return None
        p, dueno = self.partida, self._dueno()
        if p.por_limpiar(dueno) < 0.05:
            return None
        riesgo = p.riesgo(p.mano) if p.mano else 0
        que = f"lente ({'infección segura' if riesgo >= 1 else f'riesgo {max(1, round(riesgo * 100))} %'})" if riesgo else "lente" if p.mano else f"estuche de {dueno.nombre}"
        if p.frasco <= 0:
            return f"Sin solución para limpiar el {que}", False
        return f"Mantén (Q): limpiar el {que}", True

    def limpiar(self, dt: float) -> float:
        if self.lavamanos() is None or self.partida.fase != "jornada":
            return 0.0
        return self.partida.limpiar(self._dueno(), B.VERTIDO * dt)

    def usar(self, o: Opcion) -> None:
        p = self.partida
        if o.accion == "hablar":
            self.boris.decir("¡Ya casi! No toques nada")
        elif o.accion == "guardar_vidas":
            n = p.guardar_vidas()
            self.avisar(f"Cofre: {p.cofre} vidas" if n else "El cofre está lleno")
        elif o.accion == "tomar_vida":
            if p.cofre < 1:
                self.avisar("El cofre está vacío: prepara vidas con mucina")
            elif p.tomar_vida():
                self._evento("recogido", self.x, self.y, "Vida")
            else:
                self.avisar("Inventario lleno")
        elif o.accion == "traer":
            if p.traer(o.amigo):
                o.amigo.ubicar(COFRE_FRENTE[0] + 34, COFRE_FRENTE[1] - 20)
                o.amigo.inmunidad = B.REVIVIR_INMUNIDAD
                nombre = self.activo.nombre
                with p.turno(o.amigo):
                    self._evento("revivida", o.amigo.x, o.amigo.y, f"{nombre} trajo de vuelta a {o.amigo.nombre}")
        elif o.accion == "recoger":
            if p.inventario.agregar(p.mesa.encargo):
                self._evento("recogido", self.x, self.y, nombre_de(p.mesa.encargo))
                p.mesa.encargo = None
            else:
                self.avisar("Inventario lleno")
        elif o.accion == "curar":
            remedio = o.persona.enfermedad.en(p.inventario.items)
            p.curar(o.persona, remedio)
            p.inventario.sacar(remedio)
            self._anunciar_cura(o.persona)
        elif o.accion == "tomar":
            p.tomar(o.persona, o.hueco)
            self._evento("tomado", self.x, self.y)
        elif o.accion == "dejar":
            antes = [q.hecho for q in p.personas]
            causa = p.dejar(o.persona, o.hueco)
            if causa:
                self._empujar_desde(o.x, o.y - 30)
                self._evento("rechazo", o.x, o.y, causa)
                if p.fase == "derrota":
                    self._evento("derrota", o.x, o.y)
                return
            self._evento("dejado", o.x, o.y)
            if p.fase == "derrota":
                self._evento("derrota", o.x, o.y)
            if o.hueco.tipo == "ojo" and p.riesgo(o.hueco.lente):
                riesgo = p.riesgo(o.hueco.lente)
                self.avisar("Mañana tendrá una infección" if riesgo >= 1 else f"Riesgo de infección: {max(1, round(riesgo * 100))} %")
            for q, hecho in zip(p.personas, antes):
                if q.hecho and not hecho:
                    self._evento("atendida", o.x, o.y, f"{q.nombre}: ¡tarea lista!")

    # --- Herramientas de los enemigos ---

    def disparar(self, x: float, y: float, angulo: float, tipo: str) -> None:
        v = B.GOTA_VELOCIDAD
        self.gotas.append(Gota(x, y, math.cos(angulo) * v, math.sin(angulo) * v, B.GOTA_VIDA, tipo))
        self._evento("estallido", x, y, tipo)

    def escupir(self, x: float, y: float, dx: float, dy: float) -> None:
        self.escupitajos.append(Escupitajo((x, y), (dx, dy)))

    def anunciar(self, tipo: str, e: E.Enemigo, texto: str) -> None:
        self._evento(tipo, e.x, e.y, texto)

    def lanzar_onda(self, x: float, y: float) -> None:
        """Anillo con una abertura al azar. Los rayos se cortan en el primer obstáculo."""
        hueco = self.azar.uniform(0, math.tau)
        alcances = []
        for i in range(B.ONDA_RAYOS):
            a = math.tau * (i + 0.5) / B.ONDA_RAYOS
            d = 0.0
            if abs(math.remainder(a - hueco, math.tau)) > B.ONDA_HUECO / 2:
                d = 14.0
                while d < B.ONDA_ALCANCE and not self.mapa.choca(x + math.cos(a) * d, y + math.sin(a) * d, 1):
                    d += 6
            alcances.append(d)
        self.ondas.append(Onda(x, y, alcances))
        self._evento("estallido", x, y, "onda")

    # --- Simulación ---

    def avanzar(self, dt: float) -> None:
        self._sobrante += min(dt, B.MAX_POR_CUADRO)
        while self._sobrante >= B.PASO and self.partida.fase == "jornada":
            self._sobrante -= B.PASO
            self._paso(B.PASO)

    def sacar_eventos(self) -> list[Evento]:
        eventos, self.eventos = self.eventos, []
        return eventos

    def _paso(self, dt: float) -> None:
        p = self.partida
        for j in p.jugadores:
            with p.turno(j):
                if j.en_pie:
                    self._gastar_estamina(dt)
                    if j.remoto:
                        self._seguir_remoto(dt)
                    else:
                        self._mover_jugador(dt * self.ritmo_gotita)
                        self._apretar_gatillo(dt)
                else:
                    j.vx = j.vy = 0.0
                    j.corriendo = False
        # Boris atiende a quien tenga más cerca.
        with p.turno(min(p.en_pie(), key=lambda j: math.dist((j.x, j.y), (self.boris.x, self.boris.y)))):
            self.boris.avanzar(self, dt)
        for j in p.en_pie():
            with p.turno(j):
                if not j.remoto:
                    self._separar_de_boris()
                j.a_salvo = self.mapa.en_santuario(j.x, j.y)
                j.inmunidad = max(0.0, j.inmunidad - dt)
                j.acido = max(0.0, j.acido - dt)
                j.limpiando = j.limpia and self.limpiar(dt) > 0
        self._repartir(dt)
        self._turno = (self._turno + 1) % 6
        for i, e in enumerate(self.enemigos):
            veces = 1
            if e.tipo not in B.JEFES and all(abs(e.x - j.x) > B.DORMIDO or abs(e.y - j.y) > B.DORMIDO for j in p.en_pie()):
                # Lejos de todos se mueve de a saltos más largos: nadie lo ve.
                veces = 6 if i % 6 == self._turno else 0
            if veces:
                with p.turno(self._presa(e)):
                    E.actualizar(e, self, veces * dt * (self.ritmo_jefes if e.tipo in B.JEFES else self.ritmo))
        self._mover_disparos(dt)
        self.mover_balas(dt)
        self._reemplazar(dt)
        for j in p.en_pie():
            with p.turno(j):
                self._recoger()
                self._colisionar()
            if p.fase != "jornada":
                return
        self._auxiliar(dt)
        self._reloj_faltantes -= dt
        if self._reloj_faltantes <= 0:
            self._reloj_faltantes = 8.0
            self._traer_faltantes()
        p.revisar_acuerdo()
        if p.fase != "jornada":
            return
        q = p.avanzar_pedidos(dt)
        if q:
            x, y = self.mapa.ojos[q.puesto].frente
            self._evento("noticia", x, y, f"{q.nombre} {'pide guardar sus lentes' if q.pedido == 'guardar' else 'pide sus lentes'}")
        self._reloj_jefe -= dt
        if self._reloj_jefe <= 0:
            for tipo in self.jefes:
                self._llega_jefe(tipo)
            self._reloj_jefe = math.inf
        self._reloj_extra -= dt
        if self._reloj_extra <= 0 and self._extras < round(p.dificultad.mobs_extra * por_jugadores(p.dificultad, len(p.jugadores))):
            self._reloj_extra = float(B.EXTRA_CADA)
            self._extras += 1
            cerca_de = self.azar.choice(p.en_pie()) if p.cooperativo else p.activo
            sala = self.mapa.sala_en(cerca_de.x, cerca_de.y)
            if sala not in SALAS:
                sala = self.azar.choice(SALAS)
            self._aparecer(self._tipo_nuevo(), sala, B.APARICION_LEJOS)

    # --- Inteligencia ---

    def campo(self) -> dict:
        """Camino hasta el jugador en turno desde las casillas cercanas."""
        j = self.activo
        celda = (int(j.x // T), int(j.y // T))
        if self._campos.get(j.numero, (None,))[0] != celda:
            self._campos[j.numero] = (celda, self.mapa.campo(j.x, j.y, B.CAMPO_ALCANCE))
        return self._campos[j.numero][1]

    def dar_alarma(self, e: E.Enemigo) -> None:
        """Avisa a los que tiene cerca: atacan juntos."""
        lejos = self.partida.dificultad.alarma
        for o in self.enemigos:
            if o is not e and not o.alerta and o.tipo not in B.JEFES and math.hypot(o.x - e.x, o.y - e.y) < lejos:
                o.memoria, o.presa = B.MEMORIA, e.presa

    def _repartir(self, dt: float) -> None:
        """Cada tanto, a los que persiguen al mismo jugador se les asigna un lado distinto para rodearlo."""
        self._reloj_reparto -= dt
        if self._reloj_reparto > 0:
            return
        self._reloj_reparto = B.REPARTO_CADA
        rodear = self.partida.dificultad.rodear
        for j in self.partida.en_pie():
            grupo = [e for e in self.enemigos if e.alerta and e.presa == j.numero and e.tipo not in B.JEFES and math.hypot(e.x - j.x, e.y - j.y) < 400]
            if len(grupo) < 2 or rodear <= 0:
                for e in grupo:
                    e.flanco = None
                continue
            angulos = {e.id: math.atan2(e.y - j.y, e.x - j.x) for e in grupo}
            # Se abren en abanico alrededor del lado del que viene la mayoría, sin cruzarse entre ellos.
            medio = math.atan2(sum(map(math.sin, angulos.values())), sum(map(math.cos, angulos.values())))
            grupo.sort(key=lambda e: math.remainder(angulos[e.id] - medio, math.tau))
            for i, e in enumerate(grupo):
                e.flanco = medio + math.tau * rodear * ((i + 0.5) / len(grupo) - 0.5)

    # --- Quién aparece ---

    def _tipo_nuevo(self) -> str:
        """La mitad de las veces, uno que suelte algo que hace falta."""
        faltan = self.partida.faltantes() if self.azar.random() < 0.5 else ()
        utiles = [m for m in B.MICROBIOS if any(q in faltan for q in BOTIN[m])]
        return self.azar.choice(utiles or tipos_del_dia(self.partida.dia))

    def _sala_cercana(self):
        """Una de las salas próximas a algún jugador, sin contar la suya: el mapa es grande y lo lejano no se ve."""
        j = self.azar.choice(self.partida.en_pie())
        aqui = self.mapa.sala_en(j.x, j.y)
        salas = sorted((s for s in SALAS if s is not aqui), key=lambda s: math.dist(((s.x + s.ancho / 2) * T, (s.y + s.alto / 2) * T), (j.x, j.y)))
        return self.azar.choice(salas[:7])

    def _traer_faltantes(self) -> None:
        """Todo tratamiento se puede preparar hoy: si nadie en el mapa suelta un químico que falta, llega quien lo suelta."""
        for q in self.partida.faltantes():
            quienes = [m for m in quien_suelta(q) if m in B.MICROBIOS]
            if quienes and sum(e.tipo in quienes for e in self.enemigos) < 2:
                self._aparecer(quienes[0], self._sala_cercana(), B.APARICION_LEJOS)

    def _presa(self, e: E.Enemigo) -> Jugador:
        """A quién persigue: el más cercano que no esté a salvo. No cambia por diferencias pequeñas."""
        en_pie = self.partida.en_pie()
        posibles = [j for j in en_pie if not j.a_salvo] or en_pie

        def lejos(j: Jugador) -> float:
            return math.dist((j.x, j.y), (e.x, e.y))

        mejor = min(posibles, key=lejos)
        actual = next((j for j in posibles if j.numero == e.presa), None)
        if actual and lejos(mejor) > lejos(actual) * B.CAMBIA_PRESA:
            return actual
        if e.presa != mejor.numero:
            e.presa, e.paso, e.ruta = mejor.numero, -1, []
        return mejor

    def _gastar_estamina(self, dt: float) -> None:
        """Correr gasta la barra; al vaciarla hay que recuperar una parte antes de volver a correr."""
        dif = self.partida.dificultad
        self.corriendo = self.correr and not self.agotada and math.hypot(*self.direccion) > 0.1
        if self.corriendo:
            self.estamina = max(0.0, self.estamina - dt / dif.estamina_segundos)
            self.agotada = self.estamina <= 0
        else:
            self.estamina = min(1.0, self.estamina + dt / dif.estamina_recarga)
            self.agotada = self.agotada and self.estamina < B.ESTAMINA_MINIMA

    def _mover_jugador(self, dt: float) -> None:
        dx, dy = self.direccion
        largo = math.hypot(dx, dy)
        v = B.VELOCIDAD_LENTE if self.partida.mano else B.VELOCIDAD_LAGRIMA
        if any(math.hypot(self.x - c.x, self.y - c.y) < B.CHARCO_RADIO for c in self.charcos):
            v *= B.CHARCO_FRENO
        if self.corriendo:
            v *= self.partida.dificultad.estamina_rapidez
        if largo > 1:
            dx, dy = dx / largo, dy / largo
        if largo > 0.1:
            self.mira = (dx / math.hypot(dx, dy), dy / math.hypot(dx, dy))
        k = 1 - math.exp(-B.ACELERACION * dt)
        self.vx += (dx * v - self.vx) * k
        self.vy += (dy * v - self.vy) * k
        self.x, self.y, _ = self.mapa.mover(
            self.x, self.y, (self.vx + self.empuje[0]) * dt, (self.vy + self.empuje[1]) * dt, B.JUGADOR_RADIO
        )
        freno = math.exp(-B.EMPUJON_FRENO * dt)
        self.empuje[0] *= freno
        self.empuje[1] *= freno
        self._dejar_rastro()

    def _dejar_rastro(self) -> None:
        # Dentro de una zona segura no deja rastro.
        if (not self.rastro or math.dist(self.rastro[-1], (self.x, self.y)) >= 12) and not self.mapa.en_santuario(self.x, self.y, 18):
            self.rastro.append((self.x, self.y))

    def _seguir_remoto(self, dt: float) -> None:
        """La mueve otro computador: va hacia donde dice estar, sin saltos por la irregularidad de la red."""
        j = self.activo
        j.silencio += dt
        # Quien la mueve cuenta la recarga; aquí solo se limita cuánto puede adelantarse.
        j.recarga -= dt
        (x, y), d = j.destino, math.dist(j.destino, (j.x, j.y))
        k = min(1.0, (5 + d * 0.25) / d) if d else 1.0
        j.x, j.y = j.x + (x - j.x) * k, j.y + (y - j.y) * k
        if k < 1 and self.mapa.choca(j.x, j.y, 2):
            j.x, j.y = x, y
        self._dejar_rastro()

    def ubicar_remoto(self, j: Jugador, x: float, y: float) -> None:
        """Dónde dice estar un invitado. Si es imposible que haya llegado, se lo devuelve a donde se lo vio."""
        if math.dist((x, y), (j.x, j.y)) > 150 + 500 * j.silencio:
            self.llevar(j, j.x, j.y)
        elif not self.mapa.choca(x, y, B.JUGADOR_RADIO - 1):
            j.destino, j.silencio = (x, y), 0.0

    def llevar(self, j: Jugador, x: float, y: float) -> None:
        """Pone a un jugador en otro lugar, también en su propio computador."""
        j.x, j.y = j.destino = x, y
        j.lugar += 1
        j.silencio = 0.0

    # --- Disparos de las gotitas ---

    def puede_disparar(self) -> bool:
        """Sin lente y fuera de las zonas seguras: donde no la pueden herir, tampoco hiere."""
        j = self.activo
        return j.en_pie and j.mano is None and not self.mapa.en_santuario(j.x, j.y)

    def _apretar_gatillo(self, dt: float) -> tuple[float, float, float] | None:
        """Dispara hacia el mouse si corresponde: mientras se mantiene el clic, o una vez por cada clic pendiente."""
        j = self.activo
        j.recarga = max(0.0, j.recarga - dt)
        if j.recarga > 0 or not (j.dispara or j.gatillo > 0) or not self.puede_disparar():
            j.gatillo = max(0.0, j.gatillo - dt)
            return None
        j.gatillo, j.recarga = 0.0, 1 / self.partida.dificultad.disparos_por_segundo
        self.lanzar(j, j.x, j.y, j.apunta)
        return j.x, j.y, j.apunta

    def disparo_remoto(self, j: Jugador, x: float, y: float, angulo: float) -> None:
        """Un disparo que un invitado ya hizo en su pantalla."""
        espera = 1 / self.partida.dificultad.disparos_por_segundo
        j.recarga = max(-espera, j.recarga)
        if j.en_pie and not j.mano and not self.mapa.en_santuario(x, y) and j.recarga <= espera and math.dist((x, y), (j.x, j.y)) < 150:
            j.recarga += espera
            self.lanzar(j, x, y, angulo)

    def lanzar(self, j: Jugador, x: float, y: float, angulo: float) -> None:
        dx, dy = math.cos(angulo), math.sin(angulo)
        j.mira = (dx, dy)
        self.balas.append(Bala(x, y, dx * B.BALA_VELOCIDAD, dy * B.BALA_VELOCIDAD, B.BALA_VIDA, j.numero))
        self.eventos.append(Evento("disparo", x, y, f"{angulo:.3f}", j.numero))

    def _alcanzado(self, b: Bala) -> E.Enemigo | None:
        for e in self.enemigos:
            if e.altura > 20:
                continue
            r = B.DEFS[e.tipo].radio + B.BALA_RADIO
            if any(math.hypot(b.x - x, b.y - y) < r for x, y in [(e.x, e.y), *e.cuerpo]):
                return e
        return None

    def mover_balas(self, dt: float, decide: bool = True) -> None:
        """`decide`: en la copia de un invitado las balas se ven chocar, pero no hieren."""
        quedan = []
        if decide and self.balas:
            for e in self.enemigos:
                for b in self.balas:
                    if e.id not in b.vistos and abs(e.x - b.x) < B.ESQUIVE_VE and abs(e.y - b.y) < B.ESQUIVE_VE and e.tipo not in B.JEFES:
                        E.esquivar(e, self, b)
        for b in self.balas:
            b.x, b.y, b.vida = b.x + b.vx * dt, b.y + b.vy * dt, b.vida - dt
            if b.vida <= 0:
                continue
            if self.mapa.choca(b.x, b.y, 2):
                self.eventos.append(Evento("chispa", b.x, b.y, "", b.de))
                continue
            e = self._alcanzado(b)
            if e is None:
                quedan.append(b)
            elif decide:
                self._herir(e, b)
        self.balas = quedan

    def _herir(self, e: E.Enemigo, b: Bala) -> None:
        if e.blindado:
            self.eventos.append(Evento("rebote", b.x, b.y, e.tipo, b.de))
            return
        dif, jefe = self.partida.dificultad, e.tipo in B.JEFES
        e.heridas += 1
        if e.heridas >= (dif.disparos_para_jefe if jefe else dif.disparos_para_matar):
            self.enemigos.remove(e)
            self.partida.puntos += B.PUNTOS_JEFE if jefe else B.PUNTOS_MOB
            self.eventos.append(Evento("muerto", e.x, e.y, e.tipo, b.de))
            self._soltar_botin(e)
            if not jefe:
                self._reemplazos.append(float(dif.segundos_reaparecer))
            return
        self.eventos.append(Evento("impacto", b.x, b.y, e.tipo, b.de))
        if e.altura == 0 and not jefe:
            v = math.hypot(b.vx, b.vy)
            e.x, e.y, _ = self.mapa.mover(e.x, e.y, b.vx / v * B.BALA_EMPUJA, b.vy / v * B.BALA_EMPUJA, B.DEFS[e.tipo].radio)
            E.arrastrar_cadena(e)
        # Se vuelve contra quien le disparó y avisa a los demás.
        if e.presa != b.de:
            e.presa, e.paso, e.ruta = b.de, -1, []
        e.memoria = B.MEMORIA
        if jefe:
            return
        self.dar_alarma(e)
        if not e.huyo and e.heridas >= dif.disparos_para_matar * B.HUIDA_DESDE:
            e.huyo = True
            e.huida = B.HUIDA_DURA if self.azar.random() < dif.huir else 0.0

    def _soltar_botin(self, e: E.Enemigo) -> None:
        """Cada microbio deja un químico suyo, de preferencia uno que falte, mucina o ambos: nunca nada. Los jefes, mucho de ambos."""
        dif, jefe = self.partida.dificultad, e.tipo in B.JEFES
        mucinas = dif.mucinas_por_jefe if jefe else int(self.azar.random() < dif.probabilidad_mucina)
        n = dif.quimicos_por_jefe if jefe else int(not mucinas or self.azar.random() < dif.probabilidad_quimico)
        faltan, items = self.partida.faltantes(), []
        for _ in range(n):
            q = self.azar.choices(BOTIN[e.tipo], [4 if faltan[q] > 0 else 1 for q in BOTIN[e.tipo]])[0]
            faltan[q] -= 1
            items.append(q)
        self._esparcir(items + ["mucina"] * mucinas, e.x, e.y)

    def _reemplazar(self, dt: float) -> None:
        """Por cada microbio muerto llega otro después de un rato, a una sala cercana."""
        self._reemplazos = [t - dt for t in self._reemplazos]
        while self._reemplazos and self._reemplazos[0] <= 0:
            self._reemplazos.pop(0)
            self._aparecer(self._tipo_nuevo(), self._sala_cercana(), B.APARICION_LEJOS)

    def _separar_de_boris(self) -> None:
        """Boris ocupa lugar: aparta a la gotita, de costado si detrás tiene una pared."""
        junto = B.JUGADOR_RADIO + B.BORIS_RADIO
        for giro in (0.0, math.pi / 2, -math.pi / 2, 0.0) * 2:
            dx, dy = self.x - self.boris.x, self.y - self.boris.y
            d = math.hypot(dx, dy)
            if d >= junto - 0.01:
                return
            a = (math.atan2(dy, dx) if d else math.pi / 2) + giro
            sale = max(junto - d, 3.0) if giro else junto - d
            x, y, _ = self.mapa.mover(self.x, self.y, math.cos(a) * sale, math.sin(a) * sale, B.JUGADOR_RADIO)
            # De costado solo sirve si lo aleja.
            if not giro or math.dist((x, y), (self.boris.x, self.boris.y)) > d:
                self.x, self.y = x, y

    def predecir(self, dt: float) -> tuple[float, float, float] | None:
        """Un paso de la gotita propia en la copia de un invitado. Devuelve su disparo, si lo hubo."""
        self._gastar_estamina(dt)
        self._mover_jugador(dt * self.ritmo_gotita)
        self._separar_de_boris()
        return self._apretar_gatillo(dt)

    def deslizar_disparos(self, dt: float) -> None:
        """Lo que vuela en línea recta. Los invitados lo calculan entre una foto y otra."""
        veloz = dt * self.ritmo
        for g in self.gotas:
            g.x += g.vx * veloz
            g.y += g.vy * veloz
            g.vida -= veloz
        for o in self.ondas:
            o.r += B.ONDA_VELOCIDAD * dt * self.ritmo_jefes
        for s in self.escupitajos:
            s.t = min(1.0, s.t + veloz / B.ESCUPE_VUELO)

    def _mover_disparos(self, dt: float) -> None:
        self.deslizar_disparos(dt)
        self.ondas = [o for o in self.ondas if o.r < B.ONDA_ALCANCE]
        self.gotas = [
            g for g in self.gotas
            if g.vida > 0 and not self.mapa.choca(g.x, g.y, 2) and not self.mapa.en_santuario(g.x, g.y)
        ]
        for s in self.escupitajos:
            if s.t >= 1 and not self.mapa.choca(*s.destino, 6) and not self.mapa.en_santuario(*s.destino, B.CHARCO_RADIO):
                self.charcos.append(Charco(*s.destino, B.CHARCO_VIDA))
                self._evento("estallido", *s.destino, "charco")
        self.escupitajos = [s for s in self.escupitajos if s.t < 1]
        for c in self.charcos:
            c.vida -= dt
        self.charcos = [c for c in self.charcos if c.vida > 0]

    def _colisionar(self) -> None:
        if self.inmunidad > 0 or self.a_salvo:
            return
        r = B.JUGADOR_RADIO
        for e in self.enemigos:
            if not e.peligroso:
                continue
            d = B.DEFS[e.tipo]
            for x, y in [(e.x, e.y), *([] if e.tipo in B.JEFES else e.cuerpo)]:
                if math.hypot(self.x - x, self.y - y) < r + d.radio:
                    jefe = e.tipo in B.JEFES
                    if jefe:
                        e.pausa = B.JEFE_PAUSA
                    self._golpe(d.dano, x, y, f"el jefe {d.nombre}" if jefe else f"un {d.nombre.lower()}", FOCOS[e.tipo])
                    return
        for g in self.gotas:
            if math.hypot(self.x - g.x, self.y - g.y) < r + B.GOTA_RADIO:
                self.gotas.remove(g)
                self._golpe(B.GOTA_DANO, g.x, g.y, *(("una aguja de bacteriófago", "virus") if g.tipo == "aguja" else ("una gota de estafilococo", "conjuntivitis")))
                return
        for o in self.ondas:
            d = math.hypot(self.x - o.x, self.y - o.y)
            rayo = int((math.atan2(self.y - o.y, self.x - o.x) % math.tau) / math.tau * B.ONDA_RAYOS) % B.ONDA_RAYOS
            if abs(d - o.r) < r + B.ONDA_GROSOR / 2 and o.r < o.alcances[rayo]:
                self._golpe(B.ONDA_DANO, o.x, o.y, "la onda del Superfago", "virus")
                return
        if self.activo.acido <= 0 and any(math.hypot(self.x - c.x, self.y - c.y) < B.CHARCO_RADIO for c in self.charcos):
            self.activo.acido = B.INMUNIDAD
            self._golpe(B.CHARCO_DANO, self.x, self.y, "un charco de biopelícula", "ameba")
            # Quema de a poco: no protege de los demás golpes.
            self.inmunidad = 0.0

    def _golpe(self, dano: int, x: float, y: float, culpable: str, foco: str = "bacteria") -> None:
        dano = max(1, round(dano * self.partida.dificultad.dano))
        self.inmunidad = B.INMUNIDAD
        self._empujar_desde(x, y)
        texto = f"Lente +{dano * self.partida.dificultad.suciedad_por_golpe:.0f}" if self.partida.mano else f"-{dano}"
        self.partida.golpear(dano, culpable, foco)
        self._evento("toque", self.x, self.y, texto)
        if self.partida.fase == "derrota":
            self._evento("derrota", self.x, self.y)
        elif self.activo.estado == "caida":
            self._evento("caida", self.x, self.y, f"¡{self.activo.nombre} cayó!")

    def _recoger(self) -> None:
        for o in self.objetos:
            cerca = math.hypot(self.x - o.x, self.y - o.y) < B.JUGADOR_RADIO + B.OBJETO_RADIO
            mio = o.suelto and o.de == self.activo.numero
            if mio and not cerca:
                o.suelto = mio = False
            if cerca and not mio and self.partida.inventario.agregar(o.tipo):
                self.objetos.remove(o)
                self._evento("recogido", o.x, o.y, nombre_de(o.tipo))
                return

    def _llega_jefe(self, tipo: str) -> None:
        ocupadas = [self.mapa.sala_en(j.x, j.y) for j in self.partida.jugadores]
        salas = [s for s in SALAS if s not in ocupadas]
        # De una sala próxima: el mapa es grande.
        salas.sort(key=lambda s: math.dist(((s.x + s.ancho / 2) * T, (s.y + s.alto / 2) * T), (self.x, self.y)) * self.azar.uniform(0.8, 1.4))
        for sala in salas:
            punto = self._lugar(sala, 16, 380, [])
            if punto:
                self.enemigos.append(E.Enemigo(tipo, *punto, punto))
                self._evento("jefe", *punto, tipo)
                return

    def _empujar_desde(self, x: float, y: float) -> None:
        d = math.hypot(self.x - x, self.y - y)
        if d > 0:
            self.activo.empujones += 1
            self.empuje = [(self.x - x) / d * B.EMPUJON, (self.y - y) / d * B.EMPUJON]

    def _lugar(self, sala, radio: float, lejos: float, otros: list) -> tuple[float, float] | None:
        """Punto libre de la sala, separado de los jugadores y de `otros`."""
        for _ in range(60):
            x = self.azar.uniform(sala.x * T, (sala.x + sala.ancho) * T)
            y = self.azar.uniform(sala.y * T, (sala.y + sala.alto) * T)
            if (
                all(math.hypot(x - j.x, y - j.y) >= lejos for j in self.partida.jugadores)
                and all(math.hypot(x - o.x, y - o.y) >= 46 for o in otros)
                and not self.mapa.choca(x, y, radio + 4)
                and not self.mapa.en_santuario(x, y, radio + 8)
            ):
                return x, y
        return None

    def _aparecer(self, tipo: str, sala, lejos: float) -> None:
        punto = self._lugar(sala, B.MICROBIOS[tipo].radio, lejos, self.enemigos)
        if punto:
            self.enemigos.append(E.Enemigo(tipo, *punto, punto, self.azar.uniform(-math.pi, math.pi)))
