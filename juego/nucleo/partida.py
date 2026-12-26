"""Personas, días, tareas y puntos."""

import random
from collections import Counter
from dataclasses import dataclass

from .. import balance as B
from . import contaminacion
from .contaminacion import limitar, mostrar, pasar_noche, perdido
from .emparejamiento import OCUPADO, ojo_para, rechazo
from .jugador import Jugador, Turno, del_activo
from .medicina import NIVELES, RECETAS, Enfermedad, Inventario, Mesa, receta_de
from .modelo import LADOS, Hueco, Lente, Persona, Receta, Resumen

# Cada cara tiene su nombre.
NOMBRES = {0: "Ana", 1: "Bruno", 2: "Carla", 3: "Diego", 4: "Elena", 5: "Félix", 10: "Gina", 11: "Hugo",
           6: "Toby", 7: "Rocky", 8: "Michi", 9: "Pelusa", 12: "Copo", 13: "Canela", 14: "Sombra", 15: "Tigre"}

TRANSICIONES = {
    "inicio": ("jornada",),
    "jornada": ("resumen", "derrota"),
    "resumen": ("jornada",),
    "derrota": (),
}


@dataclass(frozen=True)
class Tarea:
    persona: Persona
    accion: str  # guardar, devolver o curar
    hecha: bool = False


@del_activo("vida", "inventario", "mano")
class Partida:
    def __init__(self, semilla: int, dificultad: B.Dificultad = B.DIFICULTADES[1], nombres: tuple[str, ...] = ("Gotita",)) -> None:
        self.dificultad = dificultad
        self.jugadores = [self._nuevo_jugador(i, nombre) for i, nombre in enumerate(nombres)]
        # En nombre de quién se aplican las reglas. Fuera de un `turno`, es quien usa este computador.
        self.activo = self.jugadores[0]
        # En red se duerme por acuerdo; en solitario, manteniendo la tecla.
        self.por_votos = False
        # Compartidos: la solución y la mesa. Como la vida y el inventario de cada uno, pasan de un día al siguiente.
        self.frasco = 0.0
        self.mesa = Mesa()
        self.cofre = 0
        # La solución se raciona: cuántas se prepararon hoy, y los ml de cada una que aún no se vierte.
        self.preparadas, self.tandas = 0, []
        # Tareas sorpresa que aún no llegan hoy y segundos para la próxima.
        self.pedidos, self.reloj_pedido = 0, 0.0
        self.semilla = semilla
        self.azar = random.Random(semilla)
        self.fase = "inicio"
        self.dia = 0
        self.puntos = 0
        self.racha = 1.0
        self.toques = 0
        self.personas: list[Persona] = []
        self.titulo_derrota = self.causa_derrota = ""
        self.resumen: Resumen | None = None
        # Quiénes irán llegando, en orden. Cada uno tiene su lugar y no se va.
        self._por_llegar = [(cara, NOMBRES[cara]) for cara in self._elenco()]
        self._puntos_al_empezar = 0

    def _pasar_a(self, fase: str) -> None:
        if fase not in TRANSICIONES[self.fase]:
            raise ValueError(f"Transición inválida: {self.fase} -> {fase}")
        self.fase = fase

    # --- Jugadores ---

    def _nuevo_jugador(self, numero: int, nombre: str) -> Jugador:
        return Jugador(numero, nombre, float(B.VIDA_MAX), Inventario(self.dificultad.espacios_inventario, self.dificultad.cosas_por_espacio))

    def agregar_jugador(self, numero: int, nombre: str) -> Jugador:
        self.jugadores.append(self._nuevo_jugador(numero, nombre))
        return self.jugadores[-1]

    def quitar_jugador(self, j: Jugador) -> None:
        """Se desconectó. Lo que llevaba debe haberse devuelto antes."""
        self.jugadores.remove(j)
        self._revisar_caidas()

    def jugador(self, numero: int) -> Jugador | None:
        return next((j for j in self.jugadores if j.numero == numero), None)

    def turno(self, j: Jugador) -> Turno:
        return Turno(self, j)

    @property
    def cooperativo(self) -> bool:
        return len(self.jugadores) > 1

    def en_pie(self) -> list[Jugador]:
        return [j for j in self.jugadores if j.en_pie]

    def votantes(self) -> list[Jugador]:
        """Quienes deciden: de día, los que siguen en pie; entre un día y otro, todos."""
        return self.en_pie() if self.fase == "jornada" else self.jugadores

    def todos_listos(self) -> bool:
        return all(j.listo for j in self.votantes())

    def votar(self, fase: str) -> bool:
        """El jugador en turno quiere dormir (jornada) o seguir (resumen). Cada uno cuenta una vez por fase.

        `fase` es la que veía al pulsar: una segunda pulsación de «dormir» no sirve para «seguir».
        """
        if fase != self.fase or fase not in ("jornada", "resumen") or self.activo.listo:
            return False
        if fase == "jornada" and not (self.activo.en_pie and self.puede_terminar()):
            return False
        self.activo.listo = True
        self.revisar_acuerdo()
        return True

    def revisar_acuerdo(self) -> None:
        """Duerme si todos los que deciden ya votaron. También se revisa cuando el que faltaba se va o queda fuera."""
        if self.fase == "jornada" and self.puede_terminar() and self.todos_listos():
            self.dormir()

    def devolver_lente(self, j: Jugador) -> None:
        """Quien no puede seguir deja su lente donde estaba o, si ya no se puede, en un compartimento que corresponda."""
        lente, hueco, origen = j.mano, j.hueco, j.origen
        j.mano = j.hueco = j.origen = None
        if lente is None:
            return
        lente.tocado = False
        if hueco and hueco.lente is None and (origen is None or origen.estado == "puesto"):
            hueco.lente = lente
            return
        for p in self.personas:
            for h in p.estuche.values():
                if rechazo(lente, h) is None:
                    h.lente = lente
                    contaminacion.guardar(p, lente)
                    p.contaminacion = min(B.CONTAMINACION_MAX - 1.0, p.contaminacion)
                    for otra in self.personas:
                        self._revisar(otra)
                    return

    def _revisar_caidas(self, culpable: str = "un microbio") -> None:
        """Se pierde cuando no queda nadie en pie."""
        if self.fase != "jornada" or self.en_pie():
            return
        self._pasar_a("derrota")
        consejo = "Dispara a los microbios y prepara vidas con su mucina: no se cura al dormir."
        if self.cooperativo:
            self.titulo_derrota = "Se secaron todas"
            self.causa_derrota = f"La última gotita cayó por {culpable}. Mientras quede una en pie, puede revivir a las demás."
        else:
            self.titulo_derrota = "La gotita se secó"
            self.causa_derrota = f"Perdió su última vida por {culpable}. {consejo}"

    def caidas(self) -> list[Jugador]:
        """Esperan que las revivan: mientras tanto no se puede dormir."""
        return [j for j in self.jugadores if j.estado == "caida"]

    def fuera(self) -> list[Jugador]:
        return [j for j in self.jugadores if j.estado == "fuera"]

    def revivir(self, j: Jugador) -> None:
        j.estado, j.reloj, j.avance = "en_pie", 0.0, 0.0
        j.vida = max(1.0, min(float(B.VIDA_MAX), self.dificultad.vida_al_revivir))

    # --- Días ---

    def empezar_dia(self) -> None:
        self._pasar_a("jornada")
        self.dia += 1
        self.toques = 0
        for j in self.jugadores:
            j.listo = False
            if not j.en_pie and self.dificultad.revive_al_dormir:
                self.revivir(j)
        if not self.en_pie():
            # Quienes seguían en pie se desconectaron durante la noche.
            for j in self.jugadores:
                self.revivir(j)
        self._puntos_al_empezar = self.puntos
        self.preparadas = 0
        self._enfermar_de_noche()
        self._llegan()
        for p in self.personas:
            p.pedido, p.hecho = "curar" if p.enfermedad else "", False
        # Cada paciente pide una sola cosa por día: que lo curen, que guarden sus lentes o que se los devuelvan.
        d, sanos = self.dificultad, sum(not p.enfermedad for p in self.personas)
        self.pedidos = min(sanos, len(self.personas) - 1, int(len(self.personas) * d.tareas_sorpresa))
        self.reloj_pedido = d.segundos_entre_tareas
        for _ in range(sanos - self.pedidos):
            self._llamar()

    def _llegan(self) -> None:
        """Cada día llegan pacientes nuevos, hasta el máximo. Nadie se va aunque cambien los parámetros."""
        d = self.dificultad
        cuantos = min(d.pacientes_maximo, int(d.pacientes_dia_1 + (self.dia - 1) * d.pacientes_por_dia + 1e-6))
        while self._por_llegar and len(self.personas) < cuantos:
            self.personas.append(self._nueva_persona(*self._por_llegar.pop(0)))

    def _llamar(self) -> Persona | None:
        """Alguien pide guardar los lentes que usa, o que le traigan los que tiene guardados."""
        libres = [p for p in self.personas if not p.pedido]
        if not libres:
            return None
        p = self.azar.choice(libres)
        p.pedido, p.estado = ("guardar", "puesto") if p.estado == "ausente" else ("devolver", "espera")
        return p

    def avanzar_pedidos(self, dt: float) -> Persona | None:
        """Las tareas sorpresa llegan durante el día. Devuelve quién acaba de llamar."""
        if self.pedidos <= 0:
            return None
        self.reloj_pedido -= dt
        if not self.tareas():
            # Sin nada pendiente, la próxima se apura.
            self.reloj_pedido = min(self.reloj_pedido, 3.0)
        if self.reloj_pedido > 0:
            return None
        self.pedidos -= 1
        self.reloj_pedido = self.dificultad.segundos_entre_tareas
        return self._llamar()

    def agenda(self) -> list[Tarea]:
        """Las tareas de hoy que ya se conocen, hechas y pendientes: una por paciente."""
        return [Tarea(p, p.pedido, p.hecho) for p in self.personas if p.pedido]

    def tareas(self) -> list[Tarea]:
        """Lo pendiente ahora. Para dormir hay que terminarlo todo, también lo que falte por llegar."""
        return [t for t in self.agenda() if not t.hecha]

    def puede_terminar(self) -> bool:
        return not (self.pedidos or self.tareas() or self.caidas() or any(j.mano for j in self.jugadores))

    def dormir(self) -> None:
        """Termina el día: pasa la noche y lleva al resumen."""
        if not self.puede_terminar():
            raise ValueError("Quedan tareas pendientes")
        for j in self.jugadores:
            j.listo = False
        for p in self.personas:
            pasar_noche(p)
        self.puntos += B.PUNTOS_DIA
        self.resumen = Resumen(self.dia, self.toques, self.puntos - self._puntos_al_empezar, self.vida, self.frasco)
        self._pasar_a("resumen")

    def perder(self, p: Persona, causa: str) -> None:
        self._pasar_a("derrota")
        self.titulo_derrota = "Estuche contaminado"
        self.causa_derrota = f"El estuche de {p.nombre} llegó a 100. {causa}"

    def _ensuciar(self, puntos: float, causa: str, foco: str = "bacteria") -> None:
        """Ensucia el lente de la mano. Si llega a su límite, se pierde la partida."""
        lente = self.mano
        lente.contaminacion = limitar(lente.contaminacion + puntos)
        lente.focos[foco] += puntos
        if lente.contaminacion >= B.LENTE_LIMITE:
            self._pasar_a("derrota")
            self.titulo_derrota = "Lente perdido"
            self.causa_derrota = f"El lente del ojo {lente.ojo} ({lente.receta}) llegó a {B.LENTE_LIMITE} de contaminación {causa}."

    # --- Lentes ---

    def puede_tomar(self, p: Persona, h: Hueco) -> bool:
        return self.mano is None and h.lente is not None and (h.tipo == "estuche" or p.presente)

    def tomar(self, p: Persona, h: Hueco) -> None:
        if not self.puede_tomar(p, h):
            raise ValueError("No se puede tomar ese lente")
        self.mano, h.lente = h.lente, None
        self.activo.origen, self.activo.hueco = p if h.tipo == "ojo" else None, h

    def dejar(self, p: Persona, h: Hueco) -> str | None:
        """Deja el lente de la mano. Devuelve la causa si no corresponde."""
        lente = self.mano
        if lente is None or (h.tipo == "ojo" and not p.presente):
            raise ValueError("No se puede dejar un lente ahí")
        causa = rechazo(lente, h)
        if causa:
            # Un lugar ocupado no es un error de emparejamiento: no se castiga.
            if causa != OCUPADO:
                self.racha = 1.0
            return causa
        h.lente, self.mano = lente, None
        acreditar = p if h.tipo == "ojo" else self.activo.origen
        self.activo.origen = self.activo.hueco = None
        if acreditar and not lente.tocado:
            acreditar.limpios = min(2, acreditar.limpios + 1)
        lente.tocado = False
        if h.tipo == "estuche":
            antes = p.contaminacion
            contaminacion.guardar(p, lente)
            if perdido(p.contaminacion):
                self.perder(p, f"Tenía {mostrar(antes)} y guardaste un lente con {mostrar(lente.contaminacion)}.")
                return None
        else:
            # Un lente que puede infectar no da el premio por llegar limpio.
            p.limpios = 0 if self.riesgo(lente) else p.limpios
        for otra in self.personas:
            self._revisar(otra)
        return None

    def _revisar(self, p: Persona) -> None:
        """Atendida: sin lentes en los ojos si venía a guardarlos, o con ambos si venía a buscarlos.

        No importa en qué estuche equivalente quedaron.
        """
        if not p.pedido or p.hecho or any(j.mano and j.origen is p for j in self.jugadores):
            # No pidió nada, o alguien todavía lleva uno de sus lentes.
            return
        if p.estado == "puesto" and not any(h.lente for h in p.ojos.values()):
            p.estado = "guardado"
        elif p.estado == "espera" and all(h.lente for h in p.ojos.values()):
            p.estado = "ausente"
        else:
            return
        p.hecho = True
        if p.estado == "ausente" and self.riesgo(self._peor(p)) >= 1:
            # Es seguro que mañana amanecerá con una infección.
            self.racha = 1.0
        else:
            base = len(p.ojos) * B.PUNTOS_LENTE + p.limpios * B.PUNTOS_SIN_TOQUES
            self.puntos += round(base * self.racha)
            self.racha = min(B.RACHA_MAX, self.racha + B.RACHA_PASO)
        p.limpios = 0

    def golpear(self, dano: float, culpable: str = "un microbio", foco: str = "bacteria") -> None:
        """El lente recibe el golpe entero y la gotita solo una parte. Sin lente, lo recibe todo ella."""
        self.toques += 1
        if self.mano:
            self.mano.tocado = True
            self._ensuciar(dano * self.dificultad.suciedad_por_golpe, f"por {culpable}", foco)
            dano *= B.VIDA_CON_LENTE
        self.vida = max(0.0, self.vida - dano)
        if self.vida <= 0 and self.fase == "jornada" and self.activo.en_pie:
            j = self.activo
            j.estado, j.reloj, j.avance, j.listo = "caida", float(self.dificultad.segundos_para_revivir), 0.0, False
            self._revisar_caidas(culpable)

    # --- Vidas ---

    def usar_vida(self) -> bool:
        """Cura al jugador en turno. Falso si ya está sano."""
        if self.vida >= B.VIDA_MAX:
            return False
        self.vida = min(float(B.VIDA_MAX), self.vida + self.dificultad.puntos_por_vida)
        return True

    def guardar_vidas(self) -> int:
        """Pasa al cofre las vidas del inventario que quepan."""
        inv, n = self.inventario, 0
        while "vida" in inv.items and self.cofre < self.dificultad.capacidad_cofre:
            inv.sacar("vida")
            self.cofre, n = self.cofre + 1, n + 1
        return n

    def tomar_vida(self) -> bool:
        if self.cofre < 1 or not self.inventario.agregar("vida"):
            return False
        self.cofre -= 1
        return True

    def traer(self, j: Jugador) -> bool:
        """Gasta una vida, del cofre o propia, en alguien que quedó fuera."""
        if self.cofre:
            self.cofre -= 1
        elif "vida" in self.inventario.items:
            self.inventario.sacar("vida")
        else:
            return False
        self.revivir(j)
        return True

    # --- Solución ---

    def llenar(self) -> bool:
        """Vierte una solución preparada en la botella."""
        if self.frasco >= self.dificultad.capacidad_solucion:
            return False
        # Rinde según el día en que se preparó: guardarla para cuando haya más pacientes no la agranda.
        ml = self.tandas.pop() if self.tandas else self.ml_de_hoy()
        self.frasco = min(float(self.dificultad.capacidad_solucion), self.frasco + ml)
        return True

    def ml_de_hoy(self) -> float:
        """Lo que rinde una solución preparada hoy: en proporción a los pacientes, porque cada uno pide algo."""
        return float(self.dificultad.ml_por_tarea * len(self.personas))

    def quedan_soluciones(self) -> int:
        return max(0, self.dificultad.soluciones_por_dia - self.preparadas)

    def preparar(self) -> str | None:
        """Encarga lo que hay en la mezcla, si es una receta y aún se puede hacer hoy."""
        if receta_de(self.mesa.mezcla) == "solucion" and not self.quedan_soluciones():
            return None
        receta = self.mesa.mezclar(self.dificultad.segundos_mezcla)
        if receta == "solucion":
            self.preparadas += 1
            self.tandas.append(self.ml_de_hoy())
        return receta

    def por_limpiar(self, p: Persona | None) -> float:
        """Ml útiles ahora mismo: para el lente de la mano o, sin él, para el estuche de `p`."""
        if self.mano:
            return self.mano.contaminacion / B.LIMPIA_MANO
        if p is None:
            return 0.0
        return max([p.contaminacion / B.LIMPIA_ESTUCHE] + [l.contaminacion / B.LIMPIA_LENTE for l in p.lentes_guardados()])

    def limpiar(self, p: Persona | None, ml: float) -> float:
        """Vierte hasta `ml`, sin gastar de más. Devuelve lo usado."""
        ml = max(0.0, min(ml, self.frasco, self.por_limpiar(p)))
        self.frasco -= ml
        if self.mano:
            contaminacion.limpiar(self.mano, ml * B.LIMPIA_MANO)
        elif p:
            p.contaminacion = limitar(p.contaminacion - ml * B.LIMPIA_ESTUCHE)
            for l in p.lentes_guardados():
                contaminacion.limpiar(l, ml * B.LIMPIA_LENTE)
        return ml

    # --- Enfermedades ---

    def riesgo(self, lente: Lente) -> float:
        """Probabilidad de que ese lente infecte el ojo al día siguiente. Desde el umbral es segura."""
        d, sucio = self.dificultad, lente.contaminacion
        if sucio < B.LIMPIO:
            return 0.0
        return 1.0 if sucio >= d.umbral_infeccion else d.probabilidad_infeccion * sucio / d.umbral_infeccion

    def riesgo_de_agravar(self, lente: Lente) -> float:
        """Probabilidad de subir cada nivel de gravedad: crece desde el umbral hasta el 100 %. Antes, siempre es leve."""
        d, sucio = self.dificultad, lente.contaminacion
        if sucio < d.umbral_infeccion:
            return 0.0
        return d.probabilidad_agravar * (sucio - d.umbral_infeccion) / max(1.0, B.CONTAMINACION_MAX - d.umbral_infeccion)

    @staticmethod
    def _peor(p: Persona) -> Lente:
        """El más sucio de los lentes que lleva puestos."""
        return max((h.lente for h in p.ojos.values()), key=lambda l: l.contaminacion)

    def dosis(self, tipo: str, nivel: int) -> int:
        d = self.dificultad
        return max(1, int(getattr(d, f"dosis_{tipo}") + (nivel - 1) * d.dosis_por_gravedad + 0.5))

    def _enfermar_de_noche(self) -> None:
        """Quienes durmieron con lentes sucios pueden amanecer con una infección."""
        for p in self.personas:
            if p.estado != "ausente" or not all(h.lente for h in p.ojos.values()):
                continue
            lente = self._peor(p)
            if self.azar.random() < self.riesgo(lente):
                agrava = self.riesgo_de_agravar(lente)
                focos = +lente.focos
                self.enfermar(p, max(focos, key=focos.get) if focos else "bacteria", 1 + sum(self.azar.random() < agrava for _ in NIVELES[1:]))

    def enfermar(self, p: Persona, tipo: str, nivel: int) -> None:
        """Con una infección no se usan lentes: los que llevaba se desechan."""
        p.enfermedad = Enfermedad(tipo, nivel, self.dosis(tipo, nivel))
        p.pedido, p.hecho, p.estado = "curar", False, "guardado"
        for h in p.ojos.values():
            h.lente = None

    def curar(self, p: Persona, medicamento: str) -> bool:
        """Da una dosis. Falso si no es el medicamento que corresponde a la enfermedad y su gravedad."""
        e = p.enfermedad
        if e is None or not e.sirve(medicamento):
            return False
        e.dosis -= 1
        if e.dosis <= 0:
            # Estrena lentes y estuche: vuelve a empezar de cero.
            p.enfermedad, p.hecho, p.estado, p.contaminacion = None, True, "ausente", 0.0
            for h in p.ojos.values():
                h.lente = Lente(h.ojo, h.receta)
        return True

    def faltantes(self) -> Counter:
        """Químicos que faltan para tratar a todos los infectados, contando lo que ya se juntó."""
        tengo = self.mesa.estante + Counter(self.mesa.mezcla) + Counter(i for j in self.jugadores for i in j.inventario.items)
        if self.mesa.encargo:
            tengo[self.mesa.encargo] += 1
        faltan: Counter = Counter()
        for p in self.personas:
            e = p.enfermedad
            for _ in range(e.dosis if e else 0):
                hay = e.en(+tengo)
                if hay:
                    tengo[hay] -= 1
                else:
                    faltan.update(RECETAS[e.remedio].quimicos)
        return faltan - tengo

    # --- Configuraciones ---

    def ajustar(self, dificultad: B.Dificultad) -> None:
        """Cambian los parámetros a mitad de la partida."""
        self.dificultad = dificultad
        for j in self.jugadores:
            j.inventario.espacios, j.inventario.por_espacio = dificultad.espacios_inventario, dificultad.cosas_por_espacio

    # --- Creación ---

    def _elenco(self) -> list[int]:
        """Caras en el orden de sus puestos: personas y mascotas alternadas, y perros con gatos."""
        personas = self.azar.sample(B.PERSONAS, len(B.PERSONAS))
        especies = [self.azar.sample(B.PERROS, len(B.PERROS)), self.azar.sample(B.GATOS, len(B.GATOS))]
        self.azar.shuffle(especies)
        mascotas = [cara for par in zip(*especies) for cara in par][:B.MASCOTAS]
        grupos = [personas, mascotas]
        self.azar.shuffle(grupos)
        return [g[i] for i in range(len(personas)) for g in grupos if i < len(g)]

    def _nueva_persona(self, cara: int, nombre: str) -> Persona:
        n = len(self.personas)
        recetas: dict[str, Receta] = {}
        for ojo in LADOS:
            conocidas = [p.ojos[ojo].receta for p in self.personas]
            if conocidas and self.azar.random() < B.RECETA_COMPARTIDA:
                recetas[ojo] = self.azar.choice(conocidas)
            else:
                recetas[ojo] = self._nueva_receta(n, conocidas + list(recetas.values()))
        return Persona(
            nombre, cara, n,
            {o: Hueco("ojo", o, o, recetas[o], Lente(o, recetas[o])) for o in LADOS},
            {c: Hueco("estuche", c, ojo_para(c), recetas[ojo_para(c)]) for c in LADOS},
            llegada=self.dia,
        )

    def _nueva_receta(self, n: int, usadas: list[Receta]) -> Receta:
        pasos = round((B.ESFERA_MAX - B.ESFERA_MIN) / B.ESFERA_PASO)
        while True:
            esfera = -(B.ESFERA_MIN + self.azar.randint(0, pasos) * B.ESFERA_PASO)
            if usadas and n >= B.CON_PARECIDAS:
                # Parecida a una existente: a uno o dos pasos.
                cerca = self.azar.choice(usadas).esfera + self.azar.choice((-2, -1, 1, 2)) * B.ESFERA_PASO
                esfera = max(-B.ESFERA_MAX, min(-B.ESFERA_MIN, cerca))
            cilindro = self.azar.choice(B.CILINDROS) if n >= B.CON_ASTIGMATISMO else 0.0
            eje = self.azar.randint(1, 18) * 10 if cilindro and n >= B.CON_EJE else None
            receta = Receta(esfera, cilindro, eje)
            if receta not in usadas:
                return receta
