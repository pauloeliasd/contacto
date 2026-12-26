import math
import random
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

import parametros
from juego import balance as B
from juego.ajustes import ARCHIVO, Ajustes
from juego.nucleo import contaminacion as C
from juego.nucleo import emparejamiento as P
from juego.nucleo import enemigos as N
from juego.nucleo import medicina as M
from juego.nucleo.boris import ETAPAS, PASEO
from juego.nucleo.mapa import COFRE_FRENTE, INICIO, LABORATORIO, MESA_FRENTE, MUEBLES, SALAS, T, Mapa
from juego.nucleo.modelo import LADOS, Hueco, Lente, Receta
from juego.nucleo.mundo import Charco, Mundo, Objeto, cantidad, jefes_del_dia, tipos_del_dia
from juego.nucleo.partida import Partida
from pruebas.piloto import jugar_dia

MAPA = Mapa()
# Un sitio despejado y descubierto, y el comienzo de un tramo largo hacia la derecha.
LUGAR, LARGO = (11 * T, 61.5 * T), (4 * T, 61.5 * T)


def partida(semilla=1, dia=1, **cambios):
    """El día 1 hay un solo paciente, que pide guardar sus lentes; el día n hay n."""
    p = Partida(semilla, replace(B.DIFICULTADES[1], **{"suciedad_por_golpe": 1, **cambios}))
    p.dia = dia - 1
    p.empezar_dia()
    while p.pedidos:
        p.pedidos -= 1
        p._llamar()
    return p


def mundo(semilla=1, dia=1, vacio=True, **cambios):
    m = Mundo(partida(semilla, dia, **cambios), MAPA)
    if vacio:
        m.enemigos.clear()
        m._extras = m.partida.dificultad.mobs_extra
        m.objetos, m.jefes = [], []
    return m


def atender(p, persona):
    """Resuelve al instante la tarea de una persona, con cualquier lente válido."""
    if persona.enfermedad:
        while persona.enfermedad:
            p.curar(persona, persona.enfermedad.datos.remedio + "_f")
    elif persona.estado == "puesto":
        for h in persona.ojos.values():
            if h.lente:
                p.tomar(persona, h)
                destinos = [(q, c) for q in p.personas for c in q.estuche.values() if P.rechazo(p.mano, c) is None]
                p.dejar(*p.azar.choice(destinos))
    else:
        for h in persona.ojos.values():
            if h.lente is None:
                fuentes = [
                    (q, c) for q in p.personas for c in q.estuche.values()
                    if c.lente and c.lente.ojo == h.ojo and c.lente.receta == h.receta
                ]
                p.tomar(*p.azar.choice(fuentes))
                p.dejar(persona, h)


def asear(p):
    """Todo limpio: para probar el ir y venir de los lentes sin perder por suciedad ni infectar a nadie."""
    for q in p.personas:
        q.contaminacion = 0
        for h in (*q.ojos.values(), *q.estuche.values()):
            if h.lente:
                h.lente.contaminacion = 0


class Reglas(unittest.TestCase):
    def test_cruce_y_su_inversa(self):
        self.assertEqual(P.compartimento_para("derecho", True), "izquierdo")
        self.assertEqual(P.compartimento_para("derecho", False), "derecho")
        for cruzado in (True, False):
            for ojo in LADOS:
                self.assertEqual(P.ojo_para(P.compartimento_para(ojo, cruzado), cruzado), ojo)

    def test_rechazos(self):
        r = Receta(-1.5, -0.75, 90)
        l = Lente("derecho", r)
        self.assertIsNone(P.rechazo(l, Hueco("estuche", "izquierdo", "derecho", Receta(-1.5, -0.75, 90))))
        self.assertEqual(P.rechazo(l, Hueco("estuche", "derecho", "izquierdo", r)), P.LADO_EQUIVOCADO)
        for otra in (Receta(-1.75, -0.75, 90), Receta(-1.5, -1.25, 90), Receta(-1.5, -0.75, 80)):
            self.assertEqual(P.rechazo(l, Hueco("ojo", "derecho", "derecho", otra)), P.RECETA_DISTINTA)

    def test_cruce_al_guardar_y_al_devolver(self):
        p = partida()
        ana = p.personas[0]
        p.tomar(ana, ana.ojos["derecho"])
        self.assertEqual(p.dejar(ana, ana.estuche["derecho"]), P.LADO_EQUIVOCADO)
        self.assertEqual((p.mano.contaminacion, p.racha), (0, 1), "equivocarse no ensucia")
        self.assertIsNone(p.dejar(ana, ana.estuche["izquierdo"]))
        p.tomar(ana, ana.ojos["izquierdo"])
        p.dejar(ana, ana.estuche["derecho"])
        self.assertEqual(ana.estado, "guardado")
        self.assertTrue(p.tareas() == [] and p.agenda()[0].hecha)
        ana.estado = "espera"
        p.tomar(ana, ana.estuche["izquierdo"])
        self.assertEqual(p.dejar(ana, ana.ojos["izquierdo"]), P.LADO_EQUIVOCADO)
        self.assertIsNone(p.dejar(ana, ana.ojos["derecho"]))

    def test_contaminacion(self):
        self.assertEqual(C.limitar(-5), 0)
        self.assertEqual((C.perdido(99.99), C.mostrar(99.99), C.perdido(100)), (False, "99", True))
        p = partida().personas[0]
        p.contaminacion, l = 50, Lente("derecho", Receta(-1), 20)
        p.estuche["izquierdo"].lente = l
        for _ in range(5):
            C.pasar_noche(p)
        self.assertEqual((p.contaminacion, l.contaminacion), (50, 20), "de noche nada se ensucia")
        self.assertEqual(max(l.focos, key=l.focos.get), "hongo")

    def test_sacar_y_volver_a_guardar_no_ensucia(self):
        for golpe in (0, 40):
            p = partida()
            ana = p.personas[0]
            p.tomar(ana, ana.ojos["derecho"])
            if golpe:
                p.golpear(golpe)
            casa = ana.estuche["izquierdo"]
            p.dejar(ana, casa)
            self.assertEqual(ana.contaminacion, golpe * B.TRANSFERENCIA)
            for _ in range(20):
                p.tomar(ana, casa)
                p.dejar(ana, casa)
            self.assertEqual((ana.contaminacion, casa.lente.contaminacion), (golpe * B.TRANSFERENCIA, golpe))
            # Un golpe nuevo pasa solo lo nuevo; y lo limpiado puede volver a ensuciarse.
            p.tomar(ana, casa)
            p.golpear(10)
            p.dejar(ana, casa)
            self.assertEqual(ana.contaminacion, (golpe + 10) * B.TRANSFERENCIA)
            p.frasco = 500.0
            p.limpiar(ana, 500)
            p.tomar(ana, casa)
            p.golpear(10)
            p.dejar(ana, casa)
            self.assertEqual(ana.contaminacion, 10 * B.TRANSFERENCIA)

    def test_derrota_al_guardar_pero_no_al_dormir(self):
        p = partida()
        ana = p.personas[0]
        ana.contaminacion = 95
        p.tomar(ana, ana.ojos["derecho"])
        p.golpear(10)
        p.dejar(ana, ana.estuche["izquierdo"])
        self.assertEqual(p.fase, "derrota")
        p = partida()
        atender(p, p.personas[0])
        p.personas[0].contaminacion = 95
        p.dormir()
        self.assertEqual((p.fase, p.personas[0].contaminacion), ("resumen", 95))

    def test_lente_llega_a_su_limite(self):
        p = partida()
        ana = p.personas[0]
        p.tomar(ana, ana.ojos["derecho"])
        p.golpear(B.LENTE_LIMITE - 1)
        self.assertEqual(p.fase, "jornada")
        p.golpear(1, "un estreptococo")
        self.assertEqual((p.fase, p.titulo_derrota), ("derrota", "Lente perdido"))
        self.assertIn("estreptococo", p.causa_derrota)

    def test_nada_se_ensucia_sin_un_golpe(self):
        """Lo que pasaba antes: lentes infectados sin que ningún microbio los tocara."""
        m = mundo(dia=2)
        p = m.partida
        for _ in range(20):
            for t in p.tareas():
                atender(p, t.persona)
            q = p.personas[0]
            h = next(h for h in (*q.ojos.values(), *q.estuche.values()) if h.lente)
            q.estado = "puesto" if h.tipo == "ojo" else q.estado
            p.tomar(q, h)
            m.x, m.y = Ataques.LUGAR
            for _ in range(600):
                m.enemigos.clear()
                m.avanzar(1 / 60)
            self.assertEqual(p.mano.contaminacion, 0)
            h.lente, p.mano, p.activo.origen, p.activo.hueco = p.mano, None, None, None
            q.estado = "ausente" if h.tipo == "ojo" else q.estado
            asear(p) if p.pedidos else None
            p.pedidos = 0
            for t in p.tareas():
                atender(p, t.persona)
            self.assertFalse(any(q.enfermedad for q in p.personas))
            p.dormir()
            p.empezar_dia()
            p.pedidos = 0
        self.assertTrue(all(q.contaminacion == 0 for q in p.personas))


class Limpiar(unittest.TestCase):
    def test_limpia_el_lente_en_un_lavamanos(self):
        m = mundo()
        p, ana = m.partida, m.partida.personas[0]
        p.tomar(ana, ana.ojos["derecho"])
        p.mano.contaminacion, p.frasco = 45, 20.0
        self.assertEqual(m.limpiar(1), 0, "lejos de un lavamanos no se puede")
        m.x, m.y = MAPA.estuches[0].frente
        self.assertTrue(m.limpieza()[1])
        self.assertEqual(m.limpiar(10 / B.VERTIDO), 10)
        self.assertEqual((p.mano.contaminacion, p.frasco), (30, 10))
        m.limpiar(5)
        self.assertEqual((p.mano.contaminacion, p.frasco), (15, 0))
        self.assertFalse(m.limpieza()[1])

    def test_limpia_el_estuche_sin_gastar_de_mas(self):
        p = partida()
        ana = p.personas[0]
        atender(p, ana)
        ana.contaminacion, p.frasco = 30, 100.0
        lente = ana.lentes_guardados()[0]
        lente.contaminacion = 20
        self.assertEqual(p.limpiar(ana, 10), 10)
        self.assertEqual((ana.contaminacion, lente.contaminacion), (20, 15))
        self.assertEqual(p.limpiar(ana, 500), 30)
        self.assertEqual((p.frasco, p.limpiar(ana, 5)), (60, 0))

    def test_la_botella_se_llena_usando_una_solucion(self):
        m = mundo()
        p = m.partida
        self.assertEqual(p.frasco, 0)
        m.objetos = [Objeto("solucion", m.x, m.y)]
        m.avanzar(1 / 60)
        self.assertEqual((p.frasco, p.inventario.items), (0, ["solucion"]))
        m.usar_item()
        self.assertEqual(p.inventario.items, [])
        self.assertEqual((p.frasco, m.objetos), (p.dificultad.ml_por_tarea, []))
        atender(p, p.personas[0])
        p.dormir()
        p.empezar_dia()
        self.assertEqual(p.frasco, p.dificultad.ml_por_tarea)

    def test_la_solucion_es_escasa_y_proporcional_a_los_pacientes(self):
        for dia in (1, 4, 9):
            p = partida(dia=dia, ml_por_tarea=7, soluciones_por_dia=1, capacidad_solucion=500)
            for esperado in ("solucion", None):
                p.mesa.mezcla, p.mesa.encargo = list(M.RECETAS["solucion"].quimicos), None
                self.assertEqual(p.preparar(), esperado, "una sola por día")
            self.assertEqual(len(p.mesa.mezcla), 3, "si no se puede, no se gastan los químicos")
            p.mesa.mezcla = list(M.RECETAS["vida"].quimicos)
            self.assertEqual(p.preparar(), "vida", "lo demás no se raciona")
            for q in p.personas:
                atender(p, q)
            p.dormir()
            p.empezar_dia()
            self.assertTrue(p.llenar())
            self.assertEqual(p.frasco, 7 * dia, "guardarla para después no la agranda")
            self.assertEqual(p.quedan_soluciones(), 1)


class Laboratorio(unittest.TestCase):
    def _en_la_mesa(self, *items):
        m = mundo()
        m.x, m.y = MESA_FRENTE
        m.partida.inventario.items = list(items)
        return m, m.partida

    def test_se_prepara_mezclando_lo_que_dice_el_recetario(self):
        for receta, datos in M.RECETAS.items():
            m, p = self._en_la_mesa(*reversed(datos.quimicos))
            self.assertIsNone(m.mezclar(), "sin nada en la mezcla no sale nada")
            for _ in datos.quimicos:
                self.assertTrue(p.mesa.mover(p.inventario, "inventario", 0, "mezcla"))
            self.assertEqual((m.mezclar(), p.mesa.mezcla, p.inventario.items), (receta, [], []))
            p.mesa.mezcla = list(datos.quimicos)
            self.assertIsNone(m.mezclar(), "de a una por vez")
            for _ in range(15 * 60):
                m.avanzar(1 / 60)
            o = m.opcion()
            self.assertEqual(o.accion, "recoger")
            m.usar(o)
            self.assertEqual((p.inventario.items, p.mesa.encargo), ([receta], None))

    def test_boris_recorre_sus_aparatos_y_solo_avanza_en_ellos(self):
        m, p = self._en_la_mesa()
        p.mesa.mezcla = list(M.RECETAS["solucion"].quimicos)
        m.mezclar()
        usados = []
        while not p.mesa.listo:
            antes = p.mesa.falta
            m.avanzar(1 / 60)
            if p.mesa.falta < antes and usados[-1:] != [m.boris.usa]:
                usados.append(m.boris.usa)
            self.assertFalse(MAPA.choca(m.boris.x, m.boris.y, 6), "no atraviesa muebles")
        self.assertEqual(usados, [e[0] for e in ETAPAS])

    def test_boris_pasea_y_se_detiene_a_conversar(self):
        m = mundo()
        lugares = set()
        for _ in range(400 * 60):
            m.boris.avanzar(m, 1 / 60)
            lugares.add(m.boris.usa)
            self.assertTrue(MAPA.en_laboratorio(m.boris.x, m.boris.y))
            self.assertFalse(MAPA.choca(m.boris.x, m.boris.y, 6))
        self.assertEqual(lugares - {None}, set(PASEO))
        m.x, m.y = m.boris.x, m.boris.y + 25
        quieto = (m.boris.x, m.boris.y)
        for _ in range(600):
            m.boris.avanzar(m, 1 / 60)
        self.assertEqual(quieto, (m.boris.x, m.boris.y))
        self.assertGreater(m.boris.mira[1], 0.9, "mira a quien le habla")

    def test_nadie_queda_encima_de_boris_ni_lo_traba(self):
        """La gotita lo persigue o se planta en cada puesto mientras él trabaja."""
        junto = B.JUGADOR_RADIO + B.BORIS_RADIO
        for caso in ["persigue", *MUEBLES]:
            m, p = self._en_la_mesa()
            p.mesa.mezcla = list(M.RECETAS["solucion"].quimicos)
            m.mezclar()
            if caso != "persigue":
                m.x, m.y = MUEBLES[caso].puesto
            for i in range(20 * 60):
                x, y = (m.boris.x, m.boris.y) if caso == "persigue" else MUEBLES[caso].puesto
                d = math.dist((x, y), (m.x, m.y))
                m.direccion = ((x - m.x) / d, (y - m.y) / d) if d > 2 else (0.0, 0.0)
                m.avanzar(1 / 60)
                self.assertFalse(MAPA.choca(m.x, m.y, B.JUGADOR_RADIO - 0.1), caso)
                if i > 10:
                    self.assertGreater(math.dist((m.x, m.y), (m.boris.x, m.boris.y)), junto * 0.8, caso)
            self.assertTrue(p.mesa.listo, caso)

    def test_una_mezcla_equivocada_no_gasta_nada(self):
        m, p = self._en_la_mesa()
        for mala in (["phmb", "borico"], ["phmb", "borico", "edta"], ["natamicina", "benzalconio", "benzalconio"], ["phmb", "borico", "sal", "sal"]):
            p.mesa.mezcla = list(mala)
            self.assertIsNone(m.mezclar())
            self.assertEqual((p.mesa.mezcla, p.mesa.encargo), (mala, None))

    def test_mover_entre_inventario_mezcla_y_estante(self):
        m, p = self._en_la_mesa("sal", "antibiotico", "edta", "sal", "phmb")
        mesa, inv = p.mesa, p.inventario
        self.assertEqual(inv.pilas(), [("sal", 2), ("antibiotico", 1), ("edta", 1), ("phmb", 1)])
        self.assertFalse(mesa.mover(inv, "inventario", 1, "mezcla"), "un medicamento no se mezcla")
        self.assertFalse(mesa.mover(inv, "estante", "sal", "mezcla"), "no se saca lo que no hay")
        self.assertFalse(mesa.mover(inv, "inventario", 7, "estante"))
        self.assertTrue(mesa.mover(inv, "inventario", 0, "mezcla"))
        self.assertEqual(mesa.guardar_todo(inv), 3)
        self.assertEqual((inv.items, +mesa.estante), (["antibiotico"], {"edta": 1, "sal": 1, "phmb": 1}))
        self.assertTrue(mesa.mover(inv, "estante", "sal", "mezcla") and mesa.mover(inv, "estante", "edta", "mezcla"))
        mesa.estante["phmb"] = 3
        self.assertEqual([mesa.mover(inv, "estante", "phmb", "mezcla") for _ in range(3)], [True, True, False], "caben cinco")
        inv.items = ["solucion"] * inv.espacios * inv.por_espacio
        self.assertFalse(mesa.mover(inv, "mezcla", 0, "inventario"))
        self.assertEqual(mesa.mezcla, ["sal", "sal", "edta", "phmb", "phmb"], "si no cabe, no se pierde")

    def test_las_cosas_iguales_comparten_espacio(self):
        inv = M.Inventario(3, 2)
        self.assertEqual([inv.agregar(q) for q in ("sal", "edta", "sal", "sal", "phmb", "edta", "sal")], [True, True, True, True, False, True, True])
        self.assertEqual(inv.pilas(), [("sal", 2), ("sal", 2), ("edta", 2)])
        inv.elegido = 2
        self.assertEqual((inv.quitar(2), inv.actual()), ("edta", "edta"))
        self.assertEqual((inv.quitar(2), inv.elegido, inv.actual()), ("edta", 1, "sal"))

    def test_lo_preparado_espera_si_no_hay_espacio(self):
        m, p = self._en_la_mesa()
        p.inventario.items = lleno = ["antibiotico"] * p.inventario.espacios * p.inventario.por_espacio
        p.mesa.encargo = "solucion"
        m.usar(m.opcion())
        self.assertEqual((p.inventario.items, p.mesa.encargo), (lleno, "solucion"))

    def test_dar_a_un_companero_cercano_o_dejar_en_el_suelo(self):
        m, p = self._en_la_mesa("sal", "antibiotico")
        otro = p.agregar_jugador(1, "Lía")
        otro.x, otro.y, otro.inventario = m.x + 40, m.y, M.Inventario(1)
        p.inventario.elegido = 1
        m.dar_item()
        self.assertEqual((p.inventario.items, otro.inventario.items), (["sal"], ["antibiotico"]))
        m.dar_item()
        self.assertEqual(p.inventario.items, ["sal"], "si no tiene espacio, no se pierde")
        otro.x += 200
        m.dar_item()
        self.assertEqual((p.inventario.items, m.objetos[0].tipo), ([], "sal"))
        m.avanzar(0.1)
        self.assertEqual(p.inventario.items, [], "recién soltado no se vuelve a recoger")
        m.y += 60
        m.avanzar(1 / 60)
        m.y -= 60
        m.avanzar(1 / 60)
        self.assertEqual(p.inventario.items, ["sal"])

    def test_ningun_microbio_entra_al_laboratorio(self):
        s = LABORATORIO
        alto = s.y + s.alto / 2 + 0.5
        puertas = [p for p in ((c * T, f * T) for c, f in ((s.x + s.ancho / 2, s.y - 1), (s.x + s.ancho / 2, s.y + s.alto + 1), (s.x - 1, alto), (s.x + s.ancho + 1, alto))) if not MAPA.choca(*p, 12)]
        self.assertGreaterEqual(len(puertas), 3)
        for tipo in B.DEFS:
            for puerta in puertas:
                with self.subTest(tipo=tipo, puerta=puerta):
                    m = mundo(2, 6)
                    m.x, m.y = (s.x + 6) * T, (s.y + 6) * T
                    e = N.Enemigo(tipo, *puerta, puerta, estado="normal")
                    m.enemigos.append(e)
                    for i in range(480):
                        # Alterna adentro y afuera para que lo persigan hasta la puerta.
                        m.x, m.y = puerta if i % 120 < 40 else ((s.x + 6) * T, (s.y + 6) * T)
                        m.inmunidad = 9
                        m.avanzar(1 / 60)
                        self.assertFalse(e.altura == 0 and MAPA.en_laboratorio(e.x, e.y))
                        self.assertFalse(e.altura == 0 and MAPA.choca(e.x, e.y, 1), "quedó dentro de un muro")

    def test_todo_quimico_lo_suelta_algun_microbio_comun(self):
        for q in M.QUIMICOS:
            self.assertTrue([m for m in M.quien_suelta(q) if m in B.MICROBIOS], q)
        self.assertEqual(set(M.BOTIN), set(B.DEFS))


class Enfermar(unittest.TestCase):
    def _amanecer(self, contaminacion, foco="bacteria", semilla=1, **cambios):
        """Un paciente recibe un lente con esa contaminación y pasa la noche con él."""
        p = partida(semilla, **{"pacientes_por_dia": 0, "tareas_sorpresa": 0, **cambios})
        ana = p.personas[0]
        atender(p, ana)
        p.dormir()
        p.empezar_dia()
        self.assertEqual([(t.persona, t.accion) for t in p.agenda()], [(ana, "devolver")])
        l = ana.lentes_guardados()[0]
        l.contaminacion, l.focos[foco] = contaminacion, contaminacion
        atender(p, ana)
        self.assertEqual((ana.enfermedad, [t.hecha for t in p.agenda()]), (None, [True]), "la infección aparece al otro día")
        p.dormir()
        p.empezar_dia()
        return p, ana

    def test_ciclo_guardar_devolver_curar_una_tarea_por_dia(self):
        p, ana = self._amanecer(60, "virus")
        self.assertEqual([(t.accion, t.hecha) for t in p.agenda()], [("curar", False)])
        self.assertEqual((ana.enfermedad.tipo, ana.estado, ana.presente), ("virus", "guardado", False))
        self.assertFalse(any(h.lente for h in ana.ojos.values()), "enfermo no usa lentes")
        atender(p, ana)
        self.assertEqual([(t.accion, t.hecha) for t in p.agenda()], [("curar", True)])
        self.assertTrue(p.puede_terminar())
        self.assertEqual([h.lente.contaminacion for h in ana.ojos.values()], [0, 0], "estrena lentes")
        for accion in ("guardar", "devolver", "guardar"):
            p.dormir()
            p.empezar_dia()
            self.assertEqual([t.accion for t in p.agenda()], [accion])
            atender(p, ana)

    def _casos(self, contaminacion, n=300, **cambios):
        """Niveles con que amanece en muchas partidas. Cero: no se infectó."""
        return [e.nivel if e else 0 for e in (self._amanecer(contaminacion, semilla=k, **cambios)[1].enfermedad for k in range(n))]

    def test_bajo_el_umbral_el_riesgo_crece_y_siempre_es_leve(self):
        d = {"umbral_infeccion": 50, "probabilidad_infeccion": 0.8, "probabilidad_agravar": 1.0}
        partes = []
        for sucio in (0, 12, 25, 49):
            casos = self._casos(sucio, **d)
            self.assertLessEqual(set(casos), {0, 1}, sucio)
            partes.append(sum(casos) / len(casos))
            self.assertAlmostEqual(partes[-1], 0.8 * sucio / 50, delta=0.09)
        self.assertTrue(partes[0] == 0 and partes == sorted(partes))
        self.assertEqual(set(self._casos(49, 40, **{**d, "probabilidad_infeccion": 0})), {0})

    def test_sobre_el_umbral_siempre_infecta_y_mas_sucio_es_mas_grave(self):
        d = {"umbral_infeccion": 50, "probabilidad_infeccion": 0, "probabilidad_agravar": 0.9}
        medias = []
        for sucio in (50, 70, 95):
            casos = self._casos(sucio, 200, **d)
            self.assertNotIn(0, casos)
            medias.append(sum(casos) / len(casos))
        self.assertEqual(medias[0], 1)
        self.assertTrue(medias[0] < medias[1] - 0.5 and medias[1] < medias[2] - 0.5, medias)
        self.assertEqual(set(self._casos(95, 200, **d)) - {1, 2, 3, 4}, set())
        self.assertEqual(set(self._casos(30, 30, **{**d, "umbral_infeccion": 20})) & {0}, set(), "el umbral se puede cambiar")

    def test_mas_gravedad_pide_mas_dosis_y_mejor_remedio(self):
        p = partida(dosis_virus=1, dosis_por_gravedad=1)
        self.assertEqual([p.dosis("virus", n) for n in (1, 2, 3, 4)], [1, 2, 3, 4])
        for tipo in M.ENFERMEDADES:
            leve, grave = M.Enfermedad(tipo, 1), M.Enfermedad(tipo, 3)
            self.assertLess(len(M.RECETAS[leve.remedio].quimicos), len(M.RECETAS[grave.remedio].quimicos))
            self.assertTrue(leve.sirve(grave.remedio) and not grave.sirve(leve.remedio))

    def test_curar_no_tiene_plazo(self):
        m = mundo()
        p, ana = m.partida, m.partida.personas[0]
        p.enfermar(ana, "ameba", 4)
        antes = repr(ana.enfermedad)
        for _ in range(60 * 60 * 5 // 60):
            m.enemigos.clear()
            m.avanzar(1)
        self.assertEqual((repr(ana.enfermedad), p.fase), (antes, "jornada"))

    def test_curar_pide_el_medicamento_correcto(self):
        p = partida()
        ana = p.personas[0]
        p.enfermar(ana, "hongo", 3)
        ana.enfermedad.dosis = 2
        self.assertFalse(p.curar(ana, "antibiotico_f"))
        self.assertFalse(p.curar(ana, "antifungico"), "para un caso grave hace falta el fuerte")
        self.assertTrue(p.curar(ana, "antifungico_f"))
        self.assertEqual((ana.enfermedad.dosis, p.puede_terminar()), (1, False))
        self.assertTrue(p.curar(ana, "antifungico_f"))
        self.assertEqual((ana.enfermedad, p.puede_terminar()), (None, True))
        self.assertTrue(all(t.hecha for t in p.agenda()))

    def test_se_cura_en_el_mapa_con_el_medicamento(self):
        for items, usado in ((["antiamebiano"], "antiamebiano"), (["antiamebiano_f"], "antiamebiano_f"), (["antiamebiano_f", "antiamebiano"], "antiamebiano")):
            m = mundo()
            p, ana = m.partida, m.partida.personas[0]
            p.enfermar(ana, "ameba", 2)
            ana.enfermedad.dosis = 1
            m.x, m.y = MAPA.ojos[0].frente
            p.inventario.items = list(items)
            o = m.opcion()
            self.assertEqual(o.accion, "curar")
            m.usar(o)
            self.assertEqual((ana.enfermedad, p.inventario.items), (None, [i for i in items if i != usado]))

    def test_llegan_los_microbios_que_hacen_falta(self):
        """El día 1 no hay bacteriófagos, pero si alguien necesita un antiviral, tienen que aparecer."""
        m = mundo()
        p, ana = m.partida, m.partida.personas[0]
        p.enfermar(ana, "virus", 3)
        ana.enfermedad.dosis = 2
        self.assertEqual(p.faltantes()["ganciclovir"], 4)
        for _ in range(9 * 60):
            m.avanzar(1 / 60)
        self.assertIn("bacteriofago", {e.tipo for e in m.enemigos})
        p.mesa.estante["ganciclovir"] = 3
        self.assertEqual(p.faltantes()["ganciclovir"], 1)
        p.inventario.items = ["antiviral_f", "antiviral_f"]
        self.assertFalse(p.faltantes())


class Vida(unittest.TestCase):
    def test_baja_se_conserva_y_se_recupera(self):
        m = mundo()
        p = m.partida
        p.golpear(40)
        self.assertEqual(p.vida, 60)
        atender(p, p.personas[0])
        p.dormir()
        p.empezar_dia()
        self.assertEqual(p.vida, 60)
        p.inventario.items = ["vida", "vida"]
        m.usar_item()
        self.assertEqual((p.vida, p.inventario.items), (60 + p.dificultad.puntos_por_vida, ["vida"]))
        p.vida = 100
        m.usar_item()
        self.assertEqual(p.inventario.items, ["vida"], "con la vida llena no se gasta")

    def test_con_lente_recibe_menos(self):
        p = partida()
        ana = p.personas[0]
        p.tomar(ana, ana.ojos["derecho"])
        p.golpear(20)
        self.assertEqual((p.mano.contaminacion, p.vida), (20, 100 - 20 * B.VIDA_CON_LENTE))

    def test_sin_vida_se_pierde(self):
        p = partida()
        p.golpear(100, "un estreptococo")
        self.assertEqual((p.fase, p.titulo_derrota), ("derrota", "La gotita se secó"))
        self.assertIn("estreptococo", p.causa_derrota)


class Dificultad(unittest.TestCase):
    def test_mas_dificil_menos_ayuda(self):
        facil, normal, dificil = B.DIFICULTADES
        for a, b in ((facil, normal), (normal, dificil)):
            self.assertTrue(a.dano < b.dano and a.rapidez_mobs < b.rapidez_mobs and cantidad(1, a) < cantidad(1, b))
            self.assertGreater(a.probabilidad_quimico, b.probabilidad_quimico)
            self.assertTrue(a.esquivar < b.esquivar and a.rodear < b.rodear and a.punteria < b.punteria)
            self.assertGreater(a.puntos_por_vida, b.puntos_por_vida)
            self.assertTrue(a.disparos_para_matar < b.disparos_para_matar and a.ml_por_tarea > b.ml_por_tarea)
            self.assertTrue(a.suciedad_por_golpe < b.suciedad_por_golpe and a.probabilidad_infeccion < b.probabilidad_infeccion)
        for d in B.DIFICULTADES:
            p = Partida(3, d)
            p.empezar_dia()
            self.assertEqual(Mundo(p, MAPA).objetos, [], "los químicos se consiguen cazando")

    def test_cada_dia_todo_va_mas_rapido(self):
        a, b, c = (mundo(1, dia) for dia in (1, 5, 40))
        self.assertTrue(a.ritmo < b.ritmo < c.ritmo and a.ritmo_gotita < b.ritmo_gotita < c.ritmo_gotita)
        self.assertEqual(c.ritmo, B.RITMO_MICROBIOS_TOPE)
        recorrido = []
        for m in (a, b):
            x = m.x
            m.direccion = (1.0, 0.0)
            for _ in range(30):
                m.avanzar(1 / 60)
            recorrido.append(m.x - x)
        self.assertGreater(recorrido[1], recorrido[0])


class Parametros(unittest.TestCase):
    def _mundo(self, **cambios):
        p = Partida(1, replace(B.DIFICULTADES[1], **cambios))
        p.empezar_dia()
        return Mundo(p, MAPA)

    def test_cada_parametro_se_nota_en_el_juego(self):
        m = self._mundo(mobs_dia_1=5, espacios_inventario=3, cosas_por_espacio=1, ml_por_tarea=30, capacidad_solucion=50, puntos_por_vida=33, rapidez_mobs=2.0, rapidez_jefes=0.5)
        self.assertEqual((len(m.enemigos), m.ritmo, m.ritmo_jefes), (5, 2.0, 0.5))
        p = m.partida
        p.vida = 10
        self.assertTrue(p.usar_vida() and p.llenar())
        self.assertEqual((p.vida, p.frasco), (43, 30))
        self.assertTrue(p.llenar())
        self.assertEqual((p.frasco, p.llenar()), (50, False), "la botella llena no recibe más")
        self.assertEqual([p.inventario.agregar("sal") for _ in range(4)], [True, True, True, False], "el inventario tiene límite")
        self.assertEqual(self._mundo(mobs_dia_1=0).enemigos, [])

    def test_avisa_si_algo_esta_mal_escrito(self):
        for campo, valor in (("dano", "mucho"), ("disparos_para_matar", 2.5), ("revive_al_dormir", 1), ("probabilidad_mucina", 1.5), ("jefe_cada", 0), ("mobs_dia_1", -1), ("espacios_inventario", 9), ("inventado", 1)):
            datos = {n: dict(v) for n, v in parametros.DIFICULTADES.items()}
            datos["Normal"][campo] = valor
            with self.subTest(campo), self.assertRaisesRegex(SystemExit, f"Normal.*{campo}"):
                B.leer_dificultades(datos)


class Estamina(unittest.TestCase):
    def _correr(self, m, segundos, correr=True):
        """Corre de lado a lado y devuelve lo recorrido."""
        total = 0.0
        for i in range(round(segundos * 60)):
            m.direccion, m.correr = (1.0 if i % 60 < 30 else -1.0, 0.0), correr
            x = m.x
            m.avanzar(1 / 60)
            total += abs(m.x - x)
        return total

    def test_correr_es_mas_rapido_gasta_y_se_recupera(self):
        a, b = mundo(), mundo()
        self.assertGreater(self._correr(a, 1), self._correr(b, 1, False) * 1.3)
        self.assertEqual(b.estamina, 1)
        dif = a.partida.dificultad
        self.assertAlmostEqual(a.estamina, 1 - 1 / dif.estamina_segundos, delta=0.02)
        self._correr(a, dif.estamina_segundos - 1 + 0.1)
        self.assertTrue(a.agotada and not a.corriendo)
        self._correr(a, dif.estamina_recarga * B.ESTAMINA_MINIMA * 0.8)
        self.assertFalse(a.corriendo, "agotada no puede correr todavía")
        self._correr(a, dif.estamina_recarga, False)
        self.assertEqual((a.estamina, a.agotada), (1, False))

    def test_quieta_no_gasta(self):
        m = mundo()
        m.correr = True
        m.avanzar(0.1)
        self.assertEqual(m.estamina, 1)

    def test_corriendo_con_lente_se_escapa_de_los_jefes(self):
        for dif in B.DIFICULTADES:
            for dia in (dif.jefe_desde, 10, 40):
                p = Partida(1, dif)
                p.dia = dia - 1
                p.empezar_dia()
                m = Mundo(p, MAPA)
                gotita = B.VELOCIDAD_LENTE * m.ritmo_gotita * dif.estamina_rapidez
                self.assertGreater(gotita, max(d.velocidad for d in B.JEFES.values()) * m.ritmo_jefes, (dif.nombre, dia))


class Jefes(unittest.TestCase):
    def _con(self, tipo, dx, dy=0.0):
        m = mundo(2, 6)
        m.jefes = []
        m.x, m.y = Ataques.LUGAR
        e = N.Enemigo(tipo, m.x + dx, m.y + dy, (m.x, m.y), estado="normal")
        m.enemigos.append(e)
        return m, e

    def _correr(self, m, segundos, direccion=None):
        eventos = []
        for i in range(round(segundos * 60)):
            if direccion:
                m.direccion = direccion(i / 60)
            m.avanzar(1 / 60)
            eventos += m.sacar_eventos()
        return eventos

    def test_calendario(self):
        normal = B.DIFICULTADES[1]
        self.assertEqual([len(jefes_del_dia(d, normal)) for d in range(1, 12)], [int((d - normal.jefe_desde) % normal.jefe_cada == 0 and d >= normal.jefe_desde) * (2 if d >= B.JEFES_DOBLES else 1) for d in range(1, 12)])
        self.assertEqual({jefes_del_dia(normal.jefe_desde + k * normal.jefe_cada, normal)[0] for k in range(3)}, set(B.JEFES))

    def test_persiguen_de_una_sala_a_otra(self):
        for tipo in B.JEFES:
            with self.subTest(tipo):
                m, e = self._con(tipo, 0)
                e.x, e.y = 27.5 * T, 60 * T
                self.assertIn("toque", [v.tipo for v in self._correr(m, 25)])

    def test_la_serpiente_no_se_detiene_al_cruzarse(self):
        """Antes, un círculo la enredaba y quedaba quieta: era muy fácil matarla."""
        m, e = self._con("serpiente", 0)
        m.x, m.y = LARGO[0] - T / 2 + 200, LARGO[1] - 2 * T
        e.x, e.y = m.x - 200, m.y
        m.rastro = [(e.x + 12 * i, m.y) for i in range(17)]
        cruces, quieta = 0, 0
        for i in range(8 * 60):
            a, antes = i / 60 * 6, (e.x, e.y)
            m.inmunidad, m.direccion = 9, (math.cos(a), math.sin(a))
            m.avanzar(1 / 60)
            cruces += any(math.dist(q, (e.x, e.y)) < 13 for q in e.cuerpo[5:])
            quieta += math.dist(antes, (e.x, e.y)) < 0.5
            self.assertTrue(e.estado == "normal" and e.peligroso)
        self.assertGreater(cruces, 10, "la prueba tiene que hacerla cruzarse")
        self.assertLess(quieta, 10)

    def test_la_cola_de_la_serpiente_no_hiere(self):
        m, e = self._con("serpiente", 200)
        e.huella = [(m.x, m.y)] * 100
        m.avanzar(1 / 60)
        self.assertEqual(m.partida.toques, 0)

    def test_la_ameba_se_encierra_si_la_encaras(self):
        m, e = self._con("ameba", 150)
        self._correr(m, 0.5, lambda t: (1.0, 0.0))
        self.assertEqual((e.estado, m.partida.vida), ("quiste", B.VIDA_MAX))
        m, e = self._con("ameba", 100)
        m.mira = (-1.0, 0.0)
        self.assertIn("toque", [v.tipo for v in self._correr(m, 2)])

    def test_el_quiste_resiste_los_disparos_y_no_se_repite_enseguida(self):
        m, e = self._con("ameba", 200)
        m.partida.dificultad = replace(m.partida.dificultad, segundos_quiste=2, segundos_sin_quiste=4, disparos_para_jefe=999)
        estados, heridas = [], {"quiste": 0, "normal": 0}
        for _ in range(60 * 9):
            if math.dist((e.x, e.y), (m.x, m.y)) < 80:
                e.x, e.y = m.x + 200, m.y  # la gotita inmune no la aparta
            antes, estado = e.heridas, e.estado
            m.activo.dispara, m.activo.apunta, m.inmunidad = True, math.atan2(e.y - m.y, e.x - m.x), 9
            m.avanzar(1 / 60)
            estados.append(e.estado)
            if estado == e.estado:
                heridas[estado] += e.heridas - antes
        self.assertEqual(heridas["quiste"], 0)
        self.assertGreater(heridas["normal"], 5)
        self.assertIn("rebote", [v.tipo for v in m.sacar_eventos()])
        sale = next(i for i in range(1, len(estados)) if estados[i - 1] == "quiste" and estados[i] == "normal")
        self.assertAlmostEqual(estados[:sale].count("quiste") / 60, 2, delta=0.1)
        self.assertNotIn("quiste", estados[sale:sale + 230])
        self.assertIn("quiste", estados[sale + 230:], "se puede repetir después")

    def test_la_onda_se_evita_tras_un_objeto(self):
        roca = next((c, f) for c, f in sorted(MAPA.rocas) if MAPA.pasos_jefe[f][c - 3] and MAPA.pasos_jefe[f][c + 1] and all((c - i, f) not in MAPA.rocas for i in (1, 2, 3)))
        x, y = (roca[0] + 0.5) * T, (roca[1] + 0.5) * T
        for lado, golpes in ((1, 0), (-1, 1)):
            m, _ = self._con("superfago", 0)
            m.enemigos.clear()
            m.x, m.y = x + lado * 30, y
            m.azar = random.Random(0)
            m.azar.uniform = lambda a, b: math.pi / 2
            m.lanzar_onda(x - 96, y)
            self._correr(m, 1.5)
            self.assertEqual(m.partida.toques, golpes)

    def test_esperan_lejos_de_las_zonas_seguras(self):
        for tipo in ("serpiente", "ameba"):
            m, e = self._con(tipo, 0)
            m.x, m.y = MAPA.estuches[0].frente
            e.x, e.y = m.x, m.y + 130
            self._correr(m, 4)
            self.assertGreater(math.dist((m.x, m.y), (e.x, e.y)), 170)
            self.assertEqual(m.partida.toques, 0)


class Dias(unittest.TestCase):
    def test_cada_dia_llega_alguien_y_cada_uno_pide_una_sola_cosa(self):
        for semilla in range(24):
            p = Partida(semilla)
            for dia in range(1, 21):
                p.empezar_dia()
                self.assertEqual(len(p.personas), min(dia, B.PACIENTES))
                while p.pedidos or p.tareas():
                    p.avanzar_pedidos(99)
                    tareas = p.tareas()
                    p.azar.shuffle(tareas)
                    for t in tareas:
                        atender(p, t.persona)
                    quienes = [t.persona.puesto for t in p.agenda()]
                    self.assertEqual(len(quienes), len(set(quienes)))
                self.assertEqual(len(p.agenda()), len(p.personas))
                asear(p)
                if dia % 3 == 0:
                    # Algunos lentes quedan sucios: mañana habrá enfermos.
                    for q in p.personas[::2]:
                        for h in q.ojos.values():
                            if h.lente:
                                h.lente.contaminacion = 70
                p.dormir()
                self.assertEqual(p.fase, "resumen")

    def test_no_se_duerme_con_tareas_pendientes(self):
        p = partida(dia=3)
        pendientes = p.tareas()
        self.assertGreater(len(pendientes), 2)
        for t in pendientes:
            self.assertFalse(p.puede_terminar())
            with self.assertRaises(ValueError):
                p.dormir()
            atender(p, t.persona)
        self.assertTrue(p.puede_terminar())
        q = next(q for q in p.personas if q.lentes_guardados())
        p.tomar(q, next(h for h in q.estuche.values() if h.lente))
        self.assertFalse(p.puede_terminar(), "con un lente en la mano tampoco")

    def test_los_pacientes_estan_siempre_y_en_el_mismo_lugar(self):
        for semilla in range(20):
            p = Partida(semilla, replace(B.DIFICULTADES[1], pacientes_dia_1=16))
            p.empezar_dia()
            antes = [(q.nombre, q.cara, q.puesto) for q in p.personas]
            self.assertEqual((len(antes), len({c for _, c, _ in antes}), len({n for n, _, _ in antes})), (B.PACIENTES,) * 3)
            mascotas = {c for _, c, _ in antes} - set(B.PERSONAS)
            self.assertEqual(len(mascotas), B.MASCOTAS)
            if B.MASCOTAS >= 2:
                self.assertTrue(mascotas & set(B.PERROS) and mascotas & set(B.GATOS))
            for _ in range(5):
                p.pedidos = 0
                for t in p.tareas():
                    atender(p, t.persona)
                p.dormir()
                p.empezar_dia()
            self.assertEqual(antes, [(q.nombre, q.cara, q.puesto) for q in p.personas])


class Terreno(unittest.TestCase):
    def test_todo_conectado_y_ojos_lejos_de_su_estuche(self):
        for ojos, estuche in zip(MAPA.ojos, MAPA.estuches):
            for lado in LADOS:
                self.assertTrue(MAPA.camino(INICIO, ojos.hueco(lado)))
                self.assertTrue(MAPA.camino(INICIO, estuche.hueco(lado)))
            # Desde los ojos nunca se ve su estuche.
            dx, dy = abs(ojos.x - estuche.x), abs(ojos.y - estuche.y)
            self.assertTrue(dx > B.LIENZO[0] / 2 + 60 or dy > B.LIENZO[1] / 2 + 60)

    def test_un_jefe_llega_a_todas_partes(self):
        libres = [(c, f) for f, fila in enumerate(MAPA.pasos_jefe) for c, x in enumerate(fila) if x]
        for c, f in libres[::7]:
            self.assertTrue(MAPA.camino(((c + 0.5) * T, (f + 0.5) * T), INICIO, jefe=True), (c, f))

    def test_bacterias_repartidas_y_lejos_del_inicio(self):
        for dia in (1, 6, 14):
            m = mundo(3, dia, vacio=False)
            salas = {MAPA.sala_en(e.x, e.y) for e in m.enemigos}
            self.assertGreaterEqual(len(salas), min(len(m.enemigos), len(SALAS)) - 1)
            self.assertEqual({e.tipo for e in m.enemigos}, set(tipos_del_dia(dia)))
            for e in m.enemigos:
                self.assertGreaterEqual(math.dist((e.x, e.y), INICIO), B.APARICION_LEJOS_INICIO)
                self.assertFalse(MAPA.en_santuario(e.x, e.y))


class Ataques(unittest.TestCase):
    """Cada bacteria debe atacar de verdad a un jugador quieto y descubierto."""

    LUGAR = LUGAR

    def _duelo(self, tipo, segundos=6.0):
        m = mundo(2, 6)
        m.x, m.y = self.LUGAR
        m.partida.mano = Lente("derecho", m.partida.personas[0].ojos["derecho"].receta)
        e = N.Enemigo(tipo, m.x - 150, m.y, (m.x - 150, m.y))
        m.enemigos.append(e)
        estados, eventos = set(), []
        for _ in range(round(segundos * 60)):
            m.avanzar(1 / 60)
            estados.add(e.estado)
            eventos += [v.tipo for v in m.sacar_eventos()]
        return m, estados, eventos

    def test_todas_atacan(self):
        esperado = {
            "estreptococo": {"tensa", "latigo"}, "estafilococo": {"hincha"}, "helicobacter": {"apunta", "embiste"},
            "agregatibacter": {"carga"}, "bacteriofago": {"agacha", "salta"},
        }
        self.assertEqual(set(esperado), set(B.MICROBIOS))
        for tipo, necesarios in esperado.items():
            with self.subTest(tipo):
                m, estados, eventos = self._duelo(tipo)
                self.assertLessEqual(necesarios, estados)
                self.assertIn("toque", eventos)
                self.assertGreater(m.partida.mano.contaminacion, 0)

    def test_danos_distintos(self):
        danos = [d.dano for d in B.MICROBIOS.values()]
        self.assertEqual(len(set(danos)), len(danos))

    def test_santuario_protege(self):
        m = mundo()
        m.x, m.y = MAPA.ojos[0].frente
        ana = m.partida.personas[0]
        m.partida.tomar(ana, ana.ojos["derecho"])
        for tipo in B.MICROBIOS:
            m.enemigos.append(N.Enemigo(tipo, m.x, m.y + 130, (m.x, m.y + 130)))
        for _ in range(600):
            m.avanzar(1 / 60)
        self.assertEqual(m.partida.mano.contaminacion, 0)

    def test_charco_e_inmunidad(self):
        m = mundo()
        m.x, m.y = self.LUGAR
        m.charcos.append(Charco(m.x, m.y, 9))
        for _ in range(30):
            m.avanzar(1 / 60)
        dano = round(B.CHARCO_DANO * m.partida.dificultad.dano)
        self.assertEqual((m.partida.toques, m.partida.vida), (1, 100 - dano), "sin lente también quita vida")
        self.assertEqual(m.inmunidad, 0, "el charco no protege de otros golpes")
        for _ in range(60):
            m.avanzar(1 / 60)
        self.assertEqual((m.partida.toques, m.partida.vida), (2, 100 - 2 * dano), "sigue quemando")
        ana = m.partida.personas[0]
        m.partida.tomar(ana, ana.ojos["derecho"])
        for _ in range(60):
            m.avanzar(1 / 60)
        self.assertGreater(m.partida.mano.contaminacion, 0)
        m.x += 200
        vida = m.partida.vida
        for _ in range(60):
            m.avanzar(1 / 60)
        self.assertEqual(m.partida.vida, vida)


class Disparos(unittest.TestCase):
    LUGAR = LUGAR

    def _con(self, tipo="estafilococo", lejos=90, **cambios):
        m = mundo(2, 6, **{"disparos_para_matar": 3, "disparos_para_jefe": 7, "probabilidad_mucina": 1, "mucinas_por_jefe": 9, "probabilidad_quimico": 1, "quimicos_por_jefe": 5, "huir": 0, "esquivar": 0, **cambios})
        m.x, m.y = self.LUGAR
        e = N.Enemigo(tipo, m.x + lejos, m.y, (m.x + lejos, m.y), estado="normal", pausa=99)
        m.enemigos.append(e)
        return m, e

    def _hasta_matar(self, m, e, segundos=12):
        """Dispara sin parar y devuelve cuántas balas salieron."""
        n = 0
        for _ in range(segundos * 60):
            if e not in m.enemigos:
                break
            m.activo.dispara, m.activo.apunta, m.inmunidad = True, math.atan2(e.y - m.y, e.x - m.x), 9
            m.avanzar(1 / 60)
            n += sum(v.tipo == "disparo" for v in m.sacar_eventos())
        m.activo.dispara = False
        return n

    def test_la_cadena_del_estreptococo_nunca_se_separa(self):
        """Ni al esquivar, ni al huir, ni al recibir disparos."""
        esquivo = huyo = False
        for semilla in range(4):
            m = mundo(semilla, 6, disparos_para_matar=40, esquivar=1, huir=1, segundos_entre_esquives=0.5)
            m.x, m.y = self.LUGAR
            e = N.Enemigo("estreptococo", m.x + 120, m.y, (m.x + 120, m.y), estado="normal")
            m.enemigos.append(e)
            for i in range(60 * 20):
                if e not in m.enemigos:
                    break
                m.activo.dispara, m.activo.apunta, m.inmunidad = i % 200 < 90, math.atan2(e.y - m.y, e.x - m.x), 9
                m.avanzar(1 / 60)
                puntos = [(e.x, e.y), *e.cuerpo]
                self.assertLessEqual(max(map(math.dist, puntos, puntos[1:])), B.CADENA_PASO + 0.01)
                esquivo, huyo = esquivo or e.esquive > 0, huyo or e.huida > 0
        self.assertTrue(esquivo and huyo)

    def test_ningun_microbio_muere_sin_dejar_algo(self):
        for tipo in B.MICROBIOS:
            for mucina, quimico in ((0, 0), (0.25, 0.6), (1, 0)):
                m, e = self._con(tipo, probabilidad_mucina=mucina, probabilidad_quimico=quimico)
                for _ in range(100):
                    m.objetos.clear()
                    m._soltar_botin(e)
                    self.assertIn(len(m.objetos), (1, 2), (tipo, mucina, quimico))

    def test_muere_con_los_disparos_del_parametro_y_deja_su_botin(self):
        for tipo in B.DEFS:
            m, e = self._con(tipo)
            jefe = tipo in B.JEFES
            n = self._hasta_matar(m, e)
            self.assertNotIn(e, m.enemigos, tipo)
            self.assertEqual(e.heridas, 7 if jefe else 3, tipo)
            self.assertLessEqual(n, e.heridas + 3, tipo)
            # Lo que cayó cerca ya pudo recogerse.
            botin = [o.tipo for o in m.objetos] + m.partida.inventario.items
            self.assertEqual((botin.count("mucina"), len(botin)), (9, 14) if jefe else (1, 2), tipo)
            self.assertLessEqual(set(botin) - {"mucina"}, set(M.BOTIN[tipo]), tipo)
            self.assertFalse(any(MAPA.choca(o.x, o.y, 1) for o in m.objetos))

    def test_no_se_dispara_con_un_lente(self):
        m, e = self._con()
        ana = m.partida.personas[0]
        m.partida.mano = Lente("derecho", ana.ojos["derecho"].receta)
        self.assertEqual(self._hasta_matar(m, e, 2), 0)
        self.assertEqual((e.heridas, m.balas), (0, []))
        m.partida.mano = None
        self.assertGreater(self._hasta_matar(m, e, 2), 0)

    def test_no_se_dispara_desde_ninguna_zona_segura(self):
        s = LABORATORIO
        zonas = [q.frente for q in MAPA.ojos + MAPA.estuches] + [MESA_FRENTE, COFRE_FRENTE, ((s.x + 1) * T, (s.y + 4) * T)]
        for x, y in zonas:
            m = mundo()
            m.x, m.y, m.activo.dispara = x, y, True
            for _ in range(30):
                m.avanzar(1 / 60)
            m.disparo_remoto(m.activo, x, y, 0.0)
            self.assertTrue(m.a_salvo)
            self.assertEqual(m.balas, [])
        # Justo afuera del círculo sí, y también la pueden herir.
        x, y = MAPA.estuches[0].frente
        m = mundo()
        m.x, m.y, m.activo.dispara = x, y + B.SANTUARIO + 2, True
        m.avanzar(1 / 60)
        self.assertEqual((m.a_salvo, len(m.balas)), (False, 1))

    def test_un_clic_un_disparo_y_la_cadencia_se_respeta(self):
        m = mundo(disparos_por_segundo=4)
        m.activo.dispara = True
        m.avanzar(1 / 60)
        m.activo.dispara = False
        for _ in range(60):
            m.avanzar(1 / 60)
        self.assertEqual([v.tipo for v in m.sacar_eventos()].count("disparo"), 1)
        m.activo.dispara = True
        for _ in range(120):
            m.avanzar(1 / 60)
        self.assertAlmostEqual([v.tipo for v in m.sacar_eventos()].count("disparo"), 8, delta=1)

    def test_las_paredes_detienen_las_balas(self):
        m = mundo()
        m.activo.apunta, m.activo.dispara = -math.pi / 2, True
        for _ in range(120):
            m.avanzar(1 / 60)
            self.assertFalse(any(MAPA.choca(b.x, b.y, 1) for b in m.balas))

    def test_llega_otro_en_reemplazo(self):
        m, e = self._con(segundos_reaparecer=5)
        self._hasta_matar(m, e)
        self.assertEqual(m.enemigos, [])
        for _ in range(6 * 60):
            m.avanzar(1 / 60)
        self.assertEqual(len(m.enemigos), 1)

    def test_de_la_mucina_al_cofre(self):
        m = mundo()
        p = m.partida
        m.x, m.y = MESA_FRENTE
        p.inventario.items = ["mucina"] * 3
        for _ in range(3):
            p.mesa.mover(p.inventario, "inventario", 0, "mezcla")
        self.assertEqual(m.mezclar(), "vida")
        for _ in range(15 * 60):
            m.avanzar(1 / 60)
        m.usar(m.opcion())
        self.assertEqual(p.inventario.items, ["vida"])
        m.x, m.y = COFRE_FRENTE
        self.assertFalse(MAPA.choca(m.x, m.y, B.JUGADOR_RADIO))
        self.assertTrue(MAPA.camino(INICIO, (m.x, m.y)))
        o = m.opcion()
        self.assertEqual(o.accion, "guardar_vidas")
        m.usar(o)
        self.assertEqual((p.cofre, p.inventario.items), (1, []))
        m.usar(m.opcion())
        self.assertEqual((p.cofre, p.inventario.items), (0, ["vida"]))
        m.usar(m.opcion())
        self.assertEqual(p.cofre, 1)
        m.usar(m.opcion())
        self.assertEqual(p.cofre, 0)

    def test_el_cofre_tiene_limite(self):
        p = partida(capacidad_cofre=1)
        p.inventario.items = ["vida", "sal", "vida"]
        self.assertEqual((p.guardar_vidas(), p.cofre, sorted(p.inventario.items)), (1, 1, ["sal", "vida"]))


class Suciedad(unittest.TestCase):
    def test_un_golpe_ensucia_segun_el_parametro(self):
        for k in (1, 2):
            p = partida(suciedad_por_golpe=k)
            p.tomar(p.personas[0], p.personas[0].ojos["derecho"])
            p.golpear(10)
            self.assertEqual((p.mano.contaminacion, p.vida), (10 * k, 100 - 10 * B.VIDA_CON_LENTE))


class Pedidos(unittest.TestCase):
    def test_llegan_durante_el_dia_y_hay_que_cumplirlos(self):
        for d in B.DIFICULTADES:
            p = Partida(3, d)
            p.dia = 9
            p.empezar_dia()
            m = Mundo(p, MAPA)
            m.enemigos.clear()
            total = len(p.tareas()) + p.pedidos
            self.assertEqual((total, p.pedidos), (10, int(total * d.tareas_sorpresa)))
            t = 0
            while p.pedidos or p.tareas():
                self.assertFalse(p.puede_terminar())
                if p.tareas() and t % 600 == 0:
                    asear(p)
                    atender(p, p.tareas()[0].persona)
                m.enemigos.clear()
                m.avanzar(1 / 60)
                t += 1
                self.assertLess(t, 60_000)
            self.assertEqual(sum(t.hecha for t in p.agenda()), total)
            self.assertTrue(p.puede_terminar())
            p.dormir()

    def test_cada_dia_hay_mas_hasta_el_tope(self):
        d = B.DIFICULTADES[1]
        totales = []
        for dia in (1, 4, 40):
            p = Partida(1, d)
            p.dia = dia - 1
            p.empezar_dia()
            totales.append(len(p.tareas()) + p.pedidos)
        self.assertEqual(totales, [1, 4, min(d.pacientes_maximo, B.PACIENTES)])


class Inteligencia(unittest.TestCase):
    """Los microbios son más listos, sin pegar más fuerte ni aguantar más."""

    def _con(self, *lugares, tipo="helicobacter", **cambios):
        m = mundo(2, 6, **{"esquivar": 0, "rodear": 0, "alarma": 0, "huir": 0, "punteria": 0, "disparos_para_matar": 50, **cambios})
        m.x, m.y = LUGAR
        for x, y in lugares:
            m.enemigos.append(N.Enemigo(tipo, m.x + x, m.y + y, (m.x + x, m.y + y), estado="normal", reloj=99))
        return m

    def _aciertos(self, esquivar):
        m = self._con((140, 0), tipo="estafilococo", esquivar=esquivar, segundos_entre_esquives=0)
        e = m.enemigos[0]
        for i in range(12 * 60):
            m.activo.apunta, m.activo.dispara, m.inmunidad = math.atan2(e.y - m.y, e.x - m.x), i % 30 == 0, 9
            if math.dist((e.x, e.y), (m.x, m.y)) < 110:
                e.x, e.y = m.x + 140, m.y
            m.avanzar(1 / 60)
        return e.heridas

    def test_esquivan_los_disparos(self):
        siempre, nunca = self._aciertos(1), self._aciertos(0)
        self.assertGreater(nunca, 15)
        self.assertLess(siempre, nunca * 0.5)

    def test_rodean_en_vez_de_venir_en_fila(self):
        def abertura(rodear):
            m = self._con((-150, -20), (-150, 0), (-150, 20), (-170, 0), rodear=rodear)
            mejor = 0.0
            # Antes de lanzarse, cuando todavía se puede reaccionar.
            for _ in range(5 * 60):
                if min(math.dist((e.x, e.y), (m.x, m.y)) for e in m.enemigos) < B.RODEO_CERCA:
                    break
                m.inmunidad = 9
                for e in m.enemigos:
                    e.reloj = 99
                m.avanzar(1 / 60)
                a = sorted(math.atan2(e.y - m.y, e.x - m.x) % math.tau for e in m.enemigos)
                hueco = max((b - c) % math.tau for b, c in zip(a[1:] + a[:1], a))
                mejor = max(mejor, math.tau - hueco)
            return mejor

        self.assertGreater(abertura(1), abertura(0) + 0.8)

    def test_se_avisan_entre_ellos(self):
        for alarma, alertas in ((0, 1), (400, 2)):
            m = self._con((-150, 0), (-390, 0), alarma=alarma)
            with m.partida.turno(m.activo):
                m.enemigos[1].memoria = 0
                m.dar_alarma(m.enemigos[0])
            m.enemigos[0].memoria = 1
            self.assertEqual(sum(e.alerta for e in m.enemigos), alertas)

    def test_apuntan_a_donde_vas(self):
        for punteria in (0, 1):
            m = self._con((0, -150), punteria=punteria)
            m.vx, m.vy = 120.0, 0.0
            x, _ = N._apuntar(m.enemigos[0], m, 0.5)
            self.assertAlmostEqual(x - m.x, 60 * punteria)

    def test_malherido_se_retira_una_sola_vez(self):
        m = self._con((100, 0), huir=1, disparos_para_matar=10)
        e = m.enemigos[0]
        e.heridas, e.memoria = 6, 3
        bala = type("Bala", (), {"de": 0, "x": e.x, "y": e.y, "vx": 1.0, "vy": 0.0})()
        m._herir(e, bala)
        self.assertTrue(e.huyo and e.huida > 0)
        for _ in range(90):
            m.avanzar(1 / 60)
        self.assertGreater(math.dist((e.x, e.y), (m.x, m.y)), 150)
        e.huida = 0
        m._herir(e, bala)
        self.assertEqual(e.huida, 0)

    def test_encuentran_el_camino_por_las_puertas(self):
        """Persiguen a la sala vecina aunque un muro tape la línea recta."""
        m = self._con((0, 0))
        e = m.enemigos[0]
        e.x, e.y = 27.5 * T, 60 * T
        for _ in range(14 * 60):
            e.memoria, e.reloj, m.inmunidad = 3, 99, 9
            m.avanzar(1 / 60)
        self.assertLess(math.dist((e.x, e.y), (m.x, m.y)), 130)

    def test_no_esperan_en_la_salida_de_una_zona_segura(self):
        m = self._con((0, 0))
        m.x, m.y = MAPA.estuches[0].frente
        e = m.enemigos[0]
        e.x, e.y = m.x, m.y + 110
        for _ in range(4 * 60):
            m.avanzar(1 / 60)
        self.assertGreater(math.dist((e.x, e.y), (m.x, m.y)), 170)


class Configuraciones(unittest.TestCase):
    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.archivo = Path(self.carpeta.name) / "parametros.py"
        self.archivo.write_text(ARCHIVO.read_text(encoding="utf-8"), encoding="utf-8")
        self.antes = list(B.DIFICULTADES)
        self.a = Ajustes(self.archivo)

    def tearDown(self):
        B.DIFICULTADES[:] = self.antes
        self.carpeta.cleanup()

    def test_todos_los_parametros_aparecen_con_su_explicacion(self):
        lista = [p for c in self.a.categorias.values() for p in c]
        self.assertEqual({p.campo for p in lista}, {c for c in parametros.DIFICULTADES["Normal"] if c != "descripcion"})
        self.assertTrue(all(p.paso > 0 and p.minimo < p.maximo for p in lista))
        self.assertTrue(all(len(c) <= 8 for c in self.a.categorias.values()), "más filas no caben en la pantalla")

    def test_mover_respeta_los_limites_y_lo_que_se_lee(self):
        for p in (p for c in self.a.categorias.values() for p in c):
            for sentido, tope in ((-1, p.minimo), (1, p.maximo)):
                for _ in range(1000 if p.maximo <= 200 else 40):
                    self.a.mover(0, p, sentido)
                if p.maximo <= 200 and type(self.a.valor(0, p.campo)) is not bool:
                    self.assertEqual(self.a.valor(0, p.campo), tope, p.campo)
        self.assertEqual(self.a.guardar(), "")

    def test_guarda_solo_lo_cambiado_y_conserva_los_comentarios(self):
        original = self.archivo.read_text(encoding="utf-8")
        self.a.poner(0, "dano", 1.35)
        self.a.poner(2, "revive_al_dormir", True)
        self.assertEqual(self.a.guardar(), "")
        nuevo = self.archivo.read_text(encoding="utf-8")
        cambios = [(x, y) for x, y in zip(original.splitlines(), nuevo.splitlines()) if x != y]
        self.assertEqual((len(cambios), len(original.splitlines())), (2, len(nuevo.splitlines())))
        self.assertTrue(all(x.partition("#")[2] == y.partition("#")[2] for x, y in cambios))
        datos: dict = {}
        exec(nuevo, datos)
        self.assertEqual((datos["DIFICULTADES"]["Fácil"]["dano"], datos["DIFICULTADES"]["Difícil"]["revive_al_dormir"]), (1.35, True))
        self.assertTrue(self.a.cambiado(0, "dano") and self.a.restaurar(0, "dano"))
        self.assertEqual(self.a.guardar(), "")

    def test_si_no_se_puede_escribir_lo_dice_y_no_rompe_el_archivo(self):
        self.archivo.write_text("DIFICULTADES = {}", encoding="utf-8")
        self.a.poner(1, "dano", 1.5)
        self.assertIn("No se pudo guardar", self.a.guardar())
        self.assertEqual(self.archivo.read_text(encoding="utf-8"), "DIFICULTADES = {}")

    def test_se_nota_en_la_partida_en_curso(self):
        m = mundo(1, 2, vacio=False)
        p, n = m.partida, len(m.enemigos)
        p.ajustar(replace(p.dificultad, mobs_dia_1=p.dificultad.mobs_dia_1 + 5, rapidez_mobs=2.0, espacios_inventario=3))
        m.ajustar()
        m.ajustar_cantidad()
        self.assertAlmostEqual(len(m.enemigos), n + 5, delta=1)
        self.assertEqual(p.inventario.espacios, 3)
        self.assertGreater(m.ritmo, 2)
        p.ajustar(replace(p.dificultad, mobs_dia_1=0, mobs_por_dia=0))
        m.ajustar_cantidad()
        self.assertEqual(m.enemigos, [])


class Completa(unittest.TestCase):
    def test_piloto_supera_varios_dias(self):
        p = Partida(4)
        for _ in range(3):
            p.empezar_dia()
            jugar_dia(Mundo(p, MAPA), esquiva=True)
            if p.fase == "derrota":
                break
            self.assertTrue(p.puede_terminar(), "el piloto no terminó a tiempo")
            p.dormir()
        self.assertGreaterEqual(p.dia, 2)

    def test_misma_semilla_misma_partida(self):
        def jugar(semilla):
            p = Partida(semilla)
            p.empezar_dia()
            m = Mundo(p, MAPA)
            jugar_dia(m, esquiva=False)
            return repr((p.personas, p.toques, p.puntos, m.enemigos))

        self.assertEqual(jugar(5), jugar(5))
        self.assertNotEqual(jugar(5), jugar(6))


if __name__ == "__main__":
    unittest.main()
