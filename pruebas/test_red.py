"""Cooperativo: reglas entre varios jugadores y dos juegos completos conectados por la red de este computador."""

import json
import math
import os
import random
import socket
import struct
import tempfile
import time
import unittest
import zlib
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame  # noqa: E402

from juego import balance as B  # noqa: E402
from juego import vista_mapa  # noqa: E402
from juego import vista_menus as menus  # noqa: E402
from juego import vista_sala as salas  # noqa: E402
from juego.ajustes import ARCHIVO  # noqa: E402
from juego.app import BOTON_AJUSTES, CINE, App  # noqa: E402
from juego.nucleo import enemigos as N  # noqa: E402
from juego.nucleo import ordenes  # noqa: E402
from juego.nucleo.mapa import COFRE_FRENTE, INICIO, MESA_FRENTE, T, Mapa  # noqa: E402
from juego.nucleo.mundo import LUGARES, Mundo, Objeto, cantidad  # noqa: E402
from juego.nucleo.partida import Partida  # noqa: E402
from juego.red.canal import VERSION  # noqa: E402
from juego.red.codigo import codificar, decodificar, foto  # noqa: E402

MAPA = Mapa()
# Un sitio despejado y descubierto.
LX, LY = 9 * T, 61.5 * T
CUADRO = 1 / 60


def equipo(n=2, dia=1, **cambios):
    p = Partida(1, replace(B.DIFICULTADES[1], **cambios), tuple(f"J{i}" for i in range(n)))
    p.dia = dia - 1
    p.empezar_dia()
    m = Mundo(p, MAPA)
    m.enemigos.clear()
    m.objetos.clear()
    m.jefes, m._extras = [], 999
    p.pedidos = 0
    un_paciente(p)
    return m, p, p.jugadores


def un_paciente(p):
    """Deja uno solo, que pide guardar sus lentes."""
    del p.personas[1:]
    q = p.personas[0]
    q.pedido, q.hecho, q.estado = "guardar", False, "puesto"


def tumbar(m, j):
    with m.partida.turno(j):
        j.inmunidad, j.vida = 0, 1.0
        m._golpe(20, j.x + 5, j.y, "una prueba")


class Equipo(unittest.TestCase):
    def test_todos_aparecen_en_suelo_libre(self):
        for dx, dy in LUGARES:
            self.assertFalse(MAPA.choca(INICIO[0] + dx, INICIO[1] + dy, B.JUGADOR_RADIO))
        self.assertEqual(len(LUGARES), B.JUGADORES_MAX)

    def test_mas_jugadores_mas_microbios(self):
        d = B.DIFICULTADES[1]
        self.assertEqual(cantidad(1, d, 1), d.mobs_dia_1)
        self.assertEqual(cantidad(1, d, 3), round(d.mobs_dia_1 * (1 + 2 * d.mobs_por_companero)))
        for n in (1, 2, B.JUGADORES_MAX):
            p = Partida(1, d, ("J",) * n)
            p.empezar_dia()
            self.assertEqual(len(p.tareas()) + p.pedidos, 1)
            # Alguno puede no encontrar un lugar libre.
            self.assertAlmostEqual(len(Mundo(p, MAPA).enemigos), cantidad(1, d, n), delta=2)

    def test_cada_uno_con_lo_suyo_y_la_solucion_de_todos(self):
        m, p, (a, b) = equipo()
        ordenes.ejecutar(m, b, "dar_item", [])
        b.inventario.items = ["solucion"]
        ordenes.ejecutar(m, b, "usar_item", [])
        self.assertEqual((b.inventario.items, a.inventario.items, p.frasco), ([], [], p.dificultad.ml_por_tarea))
        with p.turno(b):
            p.golpear(30)
        self.assertEqual((a.vida, b.vida), (100, 70))
        self.assertIs(p.activo, a)

    def test_se_revive_manteniendo_la_tecla_al_lado(self):
        m, p, (a, b) = equipo()
        tumbar(m, b)
        self.assertEqual((p.fase, b.estado, b.reloj), ("jornada", "caida", p.dificultad.segundos_para_revivir))
        a.x, a.y = b.x + 25, b.y
        self.assertEqual(m.opcion().accion, "revivir")
        for _ in range(60):
            m.avanzar(CUADRO)
        self.assertAlmostEqual(b.reloj, p.dificultad.segundos_para_revivir - 1, delta=0.1)
        a.ayuda = True
        for _ in range(60):
            m.avanzar(CUADRO)
        self.assertAlmostEqual(b.reloj, p.dificultad.segundos_para_revivir - 1, delta=0.1, msg="la cuenta se detiene mientras la ayudan")
        a.ayuda = False
        m.avanzar(CUADRO)
        self.assertEqual(b.avance, 0, "soltar la tecla obliga a empezar de nuevo")
        a.ayuda = True
        for _ in range(round(p.dificultad.segundos_reviviendo * 60) + 2):
            m.avanzar(CUADRO)
        self.assertEqual((b.estado, b.vida), ("en_pie", p.dificultad.vida_al_revivir))
        self.assertGreater(b.inmunidad, 1)

    def test_sin_ayuda_queda_fuera_y_no_se_pierde_nada(self):
        m, p, (a, b) = equipo(segundos_para_revivir=2)
        ana = p.personas[0]
        with p.turno(b):
            p.tomar(ana, ana.ojos["derecho"])
        lente, b.inventario.items = b.mano, ["sal", "antibiotico"]
        a.x, a.y = MESA_FRENTE
        tumbar(m, b)
        self.assertIs(b.mano, lente)
        for _ in range(130):
            m.avanzar(CUADRO)
        self.assertEqual((b.estado, b.mano, b.inventario.items), ("fuera", None, []))
        self.assertIs(ana.ojos["derecho"].lente, lente, "el lente vuelve a su ojo")
        self.assertEqual(sorted(o.tipo for o in m.objetos), ["antibiotico", "sal"])
        self.assertFalse(any(MAPA.choca(o.x, o.y, 1) for o in m.objetos))
        p.fase = "resumen"
        p.empezar_dia()
        self.assertEqual(b.estado, "fuera", "dormir no revive gratis")

    def test_se_trae_a_quien_quedo_fuera_gastando_una_vida(self):
        m, p, (a, b) = equipo(segundos_para_revivir=1)
        tumbar(m, b)
        for _ in range(70):
            m.avanzar(CUADRO)
        self.assertEqual(b.estado, "fuera")
        a.x, a.y = COFRE_FRENTE
        self.assertEqual(m.opcion().accion, "tomar_vida")
        self.assertTrue(ordenes.ejecutar(m, a, "usar", ordenes.pedido(m.opcion())))
        self.assertEqual((b.estado, a.inventario.items), ("fuera", []), "sin vidas no se puede")
        for lugar in ("cofre", "inventario"):
            b.estado = "fuera"
            p.cofre, a.inventario.items = (1, []) if lugar == "cofre" else (0, ["vida"])
            o = m.opcion()
            self.assertEqual(o.accion, "traer")
            ordenes.ejecutar(m, a, "usar", ordenes.pedido(o))
            self.assertEqual((b.estado, p.cofre, a.inventario.items), ("en_pie", 0, []))
            self.assertFalse(MAPA.choca(b.x, b.y, B.JUGADOR_RADIO))

    def test_con_el_parametro_se_revive_al_dormir(self):
        m, p, (a, b) = equipo(revive_al_dormir=True)
        b.estado, p.fase = "fuera", "resumen"
        p.empezar_dia()
        self.assertEqual((b.estado, b.vida), ("en_pie", p.dificultad.vida_al_revivir))

    def test_no_se_duerme_mientras_alguien_espera_que_lo_revivan(self):
        m, p, (a, b) = equipo(segundos_para_revivir=1)
        p.personas[0].hecho = True
        self.assertTrue(p.puede_terminar())
        tumbar(m, b)
        self.assertFalse(ordenes.ejecutar(m, a, "listo", ["jornada"]))
        for _ in range(70):
            m.avanzar(CUADRO)
        self.assertTrue(ordenes.ejecutar(m, a, "listo", ["jornada"]))
        self.assertEqual(p.fase, "resumen")
        self.assertFalse(ordenes.ejecutar(m, a, "listo", ["jornada"]), "la segunda T no cuenta como «seguir»")
        self.assertFalse(a.listo)

    def test_las_balas_son_de_todos_y_la_mucina_de_quien_la_recoge(self):
        m, p, (a, b) = equipo(disparos_para_matar=2, probabilidad_mucina=1, probabilidad_quimico=0)
        a.x, a.y, b.x, b.y = LX, LY, LX, LY + 60
        e = N.Enemigo("estafilococo", LX + 90, LY, (LX + 90, LY), estado="normal", pausa=99)
        m.enemigos.append(e)
        b.inmunidad = a.inmunidad = 99
        for j in (a, b):
            m.lanzar(j, LX + 70, LY, 0)
            m.avanzar(CUADRO)
        self.assertEqual((m.enemigos, [o.tipo for o in m.objetos]), ([], ["mucina"]))

    def test_se_pierde_solo_cuando_caen_todas(self):
        m, p, js = equipo(3)
        for j in js[:2]:
            tumbar(m, j)
            self.assertEqual(p.fase, "jornada")
        tumbar(m, js[2])
        self.assertEqual((p.fase, p.titulo_derrota), ("derrota", "Se secaron todas"))
        m, p, js = equipo(1)
        tumbar(m, js[0])
        self.assertEqual((p.fase, p.titulo_derrota), ("derrota", "La gotita se secó"))

    def test_los_enemigos_eligen_a_quien_este_mas_cerca(self):
        m, p, (a, b) = equipo()
        a.x, a.y, b.x, b.y = 26 * T, 22 * T, 38 * T, 22 * T
        a.a_salvo = b.a_salvo = False
        e = N.Enemigo("ameba", 28 * T, 22 * T, (0, 0), estado="normal")
        self.assertIs(m._presa(e), a)
        e.x = 32.5 * T
        self.assertIs(m._presa(e), a, "no duda por una diferencia pequeña")
        e.x = 36 * T
        self.assertIs(m._presa(e), b)
        b.a_salvo = True
        self.assertIs(m._presa(e), a, "deja a quien está a salvo")
        b.a_salvo, b.estado = False, "caida"
        self.assertIs(m._presa(e), a, "deja a quien cayó")

    def test_dormir_pide_acuerdo_de_quienes_siguen_en_pie(self):
        m, p, js = equipo(3)
        a, b, c = js
        self.assertFalse(ordenes.ejecutar(m, a, "listo", ["jornada"]), "hay tareas")
        for q in p.personas:
            q.hecho = True
        c.estado = "fuera"
        for _ in range(3):
            ordenes.ejecutar(m, a, "listo", ["jornada"])
            self.assertEqual((p.fase, a.listo), ("jornada", True), "por más que insista, cuenta una vez")
        ordenes.ejecutar(m, b, "listo", ["jornada"])
        self.assertEqual((p.fase, a.listo), ("resumen", False))
        for j in js:
            self.assertFalse(p.todos_listos())
            ordenes.ejecutar(m, j, "listo", ["resumen"])
        self.assertTrue(p.todos_listos())

    def test_el_voto_vale_aunque_el_otro_se_vaya_o_quede_fuera(self):
        for irse in (True, False):
            m, p, (a, b) = equipo(segundos_para_revivir=1)
            p.personas[0].hecho = True
            ordenes.ejecutar(m, a, "listo", ["jornada"])
            if irse:
                m.salir(b)
            else:
                tumbar(m, b)
            for _ in range(70):
                m.avanzar(CUADRO)
            self.assertEqual(p.fase, "resumen")

    def test_irse_en_el_resumen_no_deja_a_nadie_sin_jugar(self):
        m, p, (a, b, c) = equipo(3)
        a.estado = c.estado = "fuera"
        b.inventario.items = ["vida", "sal"]
        p.fase = "resumen"
        m.salir(b)
        self.assertEqual(sorted(a.inventario.items + c.inventario.items), ["sal", "vida"])
        p.empezar_dia()
        self.assertEqual([j.estado for j in p.jugadores], ["en_pie", "en_pie"])
        Mundo(p, MAPA).avanzar(CUADRO)

    def test_nadie_toma_dos_veces_lo_mismo(self):
        m, p, (a, b) = equipo()
        ana = p.personas[0]
        for j in (a, b):
            j.x, j.y = MAPA.ojos[0].hueco("derecho")
        with p.turno(b):
            pide = ordenes.pedido(m.opcion())
        self.assertTrue(ordenes.ejecutar(m, a, "usar", pide))
        self.assertFalse(ordenes.ejecutar(m, b, "usar", pide))
        self.assertEqual((a.mano is not None, b.mano, ana.ojos["derecho"].lente), (True, None, None))

    def test_la_tarea_espera_a_quien_aun_lleva_un_lente(self):
        m, p, (a, b) = equipo()
        ana = p.personas[0]
        for j, lado in ((a, "derecho"), (b, "izquierdo")):
            with p.turno(j):
                p.tomar(ana, ana.ojos[lado])
        with p.turno(a):
            p.dejar(ana, ana.estuche["izquierdo"])
        self.assertEqual(ana.estado, "puesto")
        with p.turno(b):
            p.dejar(ana, ana.estuche["derecho"])
        self.assertEqual(ana.estado, "guardado")

    def test_ordenes_sin_sentido_no_hacen_nada(self):
        m, p, (a, b) = equipo()
        azar = random.Random(1)
        valores = [None, True, -1, 0, 3, 10**9, 1.5, "", "sal", "inventario", "mezcla", "estante", "ojo", "tomar", "mesa", [], {}, "__class__"]
        b.x, b.y = MESA_FRENTE
        for _ in range(20_000):
            nombre = azar.choice([*ordenes.ORDENES, "dormir", "__init__"])
            b.inventario.items = ["sal", "antibiotico"][:azar.randint(0, 2)]
            ordenes.ejecutar(m, b, nombre, [azar.choice(valores) for _ in range(azar.randint(0, 4))])
        self.assertIs(p.activo, a)
        self.assertTrue(all(n >= 0 for n in p.mesa.estante.values()))

    def test_la_foto_ida_y_vuelta(self):
        p = Partida(3, nombres=("Ana", "Beto", "Caro"))
        p.dia = 9
        p.empezar_dia()
        m = Mundo(p, MAPA)
        m._reloj_jefe = 0
        for _ in range(600):
            m.avanzar(CUADRO)
            for j in p.jugadores:
                j.vida = 100
        m.lanzar_onda(1000, 700)
        datos = foto(p, m)
        texto = json.dumps(datos)
        for seccion, valor in json.loads(texto).items():
            self.assertEqual(codificar(decodificar(valor)), valor, seccion)
        self.assertLess(len(zlib.compress(texto.encode(), 1)), 20_000, "una foto tiene que ser liviana")


class Conectados(unittest.TestCase):
    """Dos aplicaciones de verdad, cada una con su ventana simulada."""

    @classmethod
    def setUpClass(cls):
        pygame.display.init()
        pygame.display.set_mode(B.LIENZO)
        cls.lienzo = pygame.Surface(B.LIENZO)

    def setUp(self):
        self.carpeta = tempfile.TemporaryDirectory()
        self.addCleanup(self.carpeta.cleanup)
        self.a, self.b = App(semilla=5), App()
        self.a.textos["nombre"], self.b.textos["nombre"] = "Lía", "Max"
        self.a.crear(puerto=0)
        self.addCleanup(self.a.cerrar)
        self.addCleanup(self.b.cerrar)
        self.puerto = self.a.red.puerto
        self.b.unirse(self.puerto)
        self.hasta(lambda: self.b.pantalla == "sala" and len(self.b.red.nombres()) == 2)

    def pasar(self, segundos=CUADRO, quieto=True):
        for _ in range(max(1, round(segundos / CUADRO))):
            for app in (self.a, self.b):
                app.actualizar(CUADRO)
            if self.a.mundo and quieto:
                self.a.partida.pedidos = 0
                self.a.mundo._reemplazos.clear()
                self.a.mundo.enemigos.clear()
                self.a.mundo._reloj_extra = 999

    def hasta(self, condicion, cuadros=1200):
        for _ in range(cuadros):
            if condicion():
                return
            self.pasar()
            time.sleep(0.0005)
        self.fail("no ocurrió a tiempo")

    def toque(self, app, k):
        app.tecla(k)
        app.soltar_tecla(k)

    def empezar(self):
        self.toque(self.a, pygame.K_RETURN)
        self.hasta(lambda: self.b.pantalla == "jornada" and self.a.pantalla == "jornada" and self.b.fundido <= 0)
        self.max = self.a.partida.jugador(1)
        self.a.partida.pedidos = 0
        if self.a.partida.dia == 1:
            un_paciente(self.a.partida)

    def poner(self, x, y):
        """Lleva al invitado a un lugar, como si hubiera caminado."""
        self.a.mundo.llevar(self.max, x, y)
        self.hasta(lambda: math.dist((self.b.mundo.x, self.b.mundo.y), (x, y)) < 2)

    def ver(self):
        for app in (self.a, self.b):
            app.dibujar(self.lienzo)

    def test_un_dia_completo_entre_dos(self):
        self.ver()
        self.empezar()
        a, b = self.a, self.b
        self.assertEqual([j.nombre for j in b.partida.jugadores], ["Lía", "Max"])
        self.assertEqual((b.partida.activo.numero, a.partida.activo.numero), (1, 0))
        # Camina: se mueve en el mismo cuadro en su pantalla, y el anfitrión lo ve.
        x = b.mundo.x
        b.tecla(pygame.K_d)
        self.b.actualizar(CUADRO)
        self.b.actualizar(CUADRO)
        self.assertGreater(b.mundo.x, x)
        self.pasar(0.5)
        self.assertGreater(self.max.x, x + 50)
        b.soltar_tecla(pygame.K_d)
        self.pasar(0.5)
        self.assertLess(math.dist((self.max.x, self.max.y), (b.mundo.x, b.mundo.y)), 3)
        self.ver()
        # Cada uno toma un lente del mismo paciente, con su escena.
        for app, lado in ((a, "derecho"), (b, "izquierdo")):
            x, y = MAPA.ojos[0].hueco(lado)
            if app is a:
                a.mundo.x, a.mundo.y = x, y
            else:
                self.poner(x, y)
            self.toque(app, pygame.K_e)
            self.assertTrue(app.cine)
            self.ver()
        self.pasar(CINE + 0.3)
        self.assertTrue(a.partida.jugadores[0].mano and self.max.mano and b.partida.mano)
        self.assertFalse(a.partida.puede_terminar())
        a.mundo.x, a.mundo.y = MAPA.estuches[0].hueco("izquierdo")
        self.poner(*MAPA.estuches[0].hueco("derecho"))
        self.toque(a, pygame.K_e)
        self.toque(b, pygame.K_e)
        self.assertIsNone(b.partida.mano, "el invitado lo ve en el acto")
        self.hasta(lambda: b.partida.puede_terminar() and a.partida.puede_terminar())
        # Le pasa un químico, que se mezcla entre los dos.
        a.partida.jugadores[0].inventario.items = ["phmb"]
        self.max.inventario.items = ["sal", "borico"]
        self.toque(a, pygame.K_g)
        self.hasta(lambda: len(b.partida.inventario.items) == 3)
        self.poner(*MESA_FRENTE)
        self.toque(b, pygame.K_e)
        self.assertEqual(b.menu, "mesa")
        self.ver()
        for _ in range(3):
            self.toque(b, pygame.K_1)
        self.assertEqual(sorted(b.partida.mesa.mezcla), ["borico", "phmb", "sal"])
        self.toque(b, pygame.K_e)
        self.hasta(lambda: a.partida.mesa.listo and b.partida.mesa.listo)
        self.assertEqual(b.menu, "")
        self.toque(b, pygame.K_e)
        self.hasta(lambda: self.max.inventario.items == ["solucion"])
        self.toque(b, pygame.K_r)
        self.hasta(lambda: a.partida.frasco == b.partida.frasco == a.partida.dificultad.ml_por_tarea and b.partida.preparadas == 1)
        # Duermen de acuerdo y siguen de acuerdo.
        self.toque(b, pygame.K_t)
        self.hasta(lambda: self.max.listo)
        self.assertEqual(a.partida.fase, "jornada")
        self.toque(a, pygame.K_t)
        self.hasta(lambda: a.pantalla == b.pantalla == "resumen" and not a.siguiente and not b.siguiente)
        self.ver()
        self.toque(a, pygame.K_e)
        self.pasar(0.5)
        self.assertEqual(a.pantalla, "resumen")
        self.toque(b, pygame.K_e)
        self.hasta(lambda: b.pantalla == "jornada" and b.partida.dia == 2 and a.partida.dia == 2)
        self.ver()

    def test_el_invitado_se_mueve_sin_que_lo_corrijan(self):
        """Con una red irregular, su gotita avanza pareja y el anfitrión la ve en el mismo sitio."""
        self.empezar()
        azar, b = random.Random(3), self.b
        b.tecla(pygame.K_d)
        antes, pasos = b.mundo.x, []
        for i in range(240):
            if i == 60:
                b.soltar_tecla(pygame.K_d)
                b.tecla(pygame.K_a)
            self.b.actualizar(CUADRO)
            # El anfitrión atiende a ratos: a veces nada, a veces varios cuadros juntos.
            for _ in range(azar.choice((0, 0, 1, 1, 4))):
                self.a.actualizar(CUADRO)
                self.a.mundo.enemigos.clear()
            pasos.append(b.mundo.x - antes)
            antes = b.mundo.x
        self.assertTrue(all(p >= 0 for p in pasos[:60]) and all(p <= 0 for p in pasos[80:]), "retrocedió")
        b.soltar_tecla(pygame.K_a)
        self.pasar(0.6)
        self.assertLess(math.dist((self.max.x, self.max.y), (b.mundo.x, b.mundo.y)), 1)

    def test_el_invitado_dispara_y_junta_mucina(self):
        self.empezar()
        a, b, m = self.a, self.b, self.a.mundo
        self.poner(LX, LY)
        e = N.Enemigo("estafilococo", LX + 90, LY, (LX + 90, LY), estado="normal", pausa=999)
        a.partida.dificultad = replace(a.partida.dificultad, probabilidad_mucina=1)
        m.enemigos.append(e)
        for _ in range(30):
            self.pasar(quieto=False)
        m.enemigos[:] = [e]
        self.assertIn(e.id, [q.id for q in b.mundo.enemigos])
        b.mover((LX + 90 - b.vista.x, LY - b.vista.y))
        self.assertTrue(b.apuntando)
        b.bajar(b.raton)
        b.actualizar(CUADRO)
        self.assertEqual(len(b.mundo.balas), 1, "sale en el mismo cuadro")
        for _ in range(240):
            self.pasar(quieto=False)
            m.enemigos[:] = [q for q in m.enemigos if q is e]
            self.max.inmunidad = a.partida.jugadores[0].inmunidad = 9
            b.mover((e.x - b.vista.x, e.y - b.vista.y))
            if e not in m.enemigos:
                break
        b.subir(b.raton)
        self.assertEqual(e.heridas, a.partida.dificultad.disparos_para_matar)
        self.assertEqual([o.tipo for o in m.objetos].count("mucina"), 1)
        self.ver()
        o = next(o for o in m.objetos if o.tipo == "mucina")
        self.poner(o.x, o.y)
        self.hasta(lambda: "mucina" in b.partida.inventario.items)

    def test_una_orden_rechazada_se_deshace_en_la_copia(self):
        self.empezar()
        a, b = self.a, self.b
        self.poner(*COFRE_FRENTE)
        a.partida.cofre = 1
        self.hasta(lambda: b.partida.cofre == 1)
        # Alguien se la lleva justo antes de que llegue el pedido del invitado.
        a.partida.cofre = 0
        self.toque(b, pygame.K_e)
        self.assertEqual(b.partida.inventario.items, ["vida"])
        self.hasta(lambda: b.partida.inventario.items == [] and b.partida.cofre == 0)

    def test_doble_t_no_salta_el_resumen_ni_revive(self):
        self.empezar()
        a, b = self.a, self.b
        self.max.estado, self.max.vida = "fuera", 0.0
        a.partida.personas[0].hecho = True
        for _ in range(8):
            self.toque(a, pygame.K_t)
            self.toque(b, pygame.K_t)
            self.pasar(0.1)
        self.assertEqual((a.partida.fase, a.partida.dia), ("resumen", 1))
        self.hasta(lambda: a.pantalla == b.pantalla == "resumen" and not a.siguiente and not b.siguiente)
        self.ver()
        self.toque(a, pygame.K_e)
        self.pasar(0.5)
        self.assertEqual(a.partida.dia, 1, "falta el otro")
        self.toque(b, pygame.K_e)
        self.hasta(lambda: b.pantalla == "jornada" and b.partida.dia == 2)
        self.assertEqual(b.partida.activo.estado, "fuera")
        self.ver()

    def test_caer_revivir_y_volver_a_la_sala(self):
        self.empezar()
        a, b, m = self.a, self.b, self.a.mundo
        m.x, m.y = LX, LY
        self.poner(LX + 30, LY)
        self.toque(b, pygame.K_TAB)
        self.assertEqual(b.menu, "fichas")
        tumbar(m, self.max)
        self.hasta(lambda: b.partida.activo.estado == "caida")
        self.pasar()
        self.assertEqual(b.menu, "", "al caer se cierra el menú")
        self.assertIn("Max", a.vista.noticia)
        self.ver()
        a.tecla(pygame.K_e)
        self.pasar(1)
        self.assertGreater(b.partida.activo.avance, 0.2)
        self.ver()
        self.hasta(lambda: b.partida.activo.en_pie)
        a.soltar_tecla(pygame.K_e)
        # El anfitrión también puede caer; pierden solo si caen los dos.
        tumbar(m, a.partida.jugadores[0])
        self.pasar(0.3)
        self.assertEqual(a.partida.fase, "jornada")
        self.ver()
        tumbar(m, self.max)
        self.hasta(lambda: a.pantalla == b.pantalla == "derrota" and not a.siguiente)
        self.ver()
        self.toque(a, pygame.K_e)
        self.hasta(lambda: a.pantalla == b.pantalla == "sala" and a.fundido <= 0)
        self.empezar()
        self.assertEqual((b.partida.dia, b.partida.vida), (1, 100))

    def test_desconectarse_y_volver_a_entrar(self):
        self.empezar()
        a, b, m = self.a, self.b, self.a.mundo
        ana = a.partida.personas[0]
        with a.partida.turno(self.max):
            a.partida.tomar(ana, ana.ojos["derecho"])
        self.max.inventario.items = ["sal"]
        b.abandonar()
        self.hasta(lambda: len(a.partida.jugadores) == 1)
        self.assertTrue(ana.ojos["derecho"].lente)
        self.assertIn("sal", [o.tipo for o in m.objetos])
        self.ver()
        b.unirse(self.puerto)
        self.hasta(lambda: b.pantalla == "jornada" and len(a.partida.jugadores) == 2)
        self.ver()
        a.abandonar()
        self.hasta(lambda: b.red is None)
        self.assertEqual(b.pantalla, "cooperativo")
        self.assertIn("se fue", b.mensaje)
        self.ver()

    def test_cada_clic_es_un_disparo(self):
        """Toques brevísimos, con cuadros más cortos que un paso del juego, y también durante la recarga."""
        self.empezar()
        self.a.mundo.llevar(self.a.partida.jugadores[0], LX, LY)
        self.poner(LX, LY + 60)
        for app in (self.a, self.b):
            salidas = []
            lanzar, yo = app.mundo.lanzar, app.partida.activo.numero

            def contar(j, *r, lanzar=lanzar, yo=yo, salidas=salidas):
                if j.numero == yo:
                    salidas.append(1)
                lanzar(j, *r)

            app.mundo.lanzar = contar
            for i in range(80):
                app.mover((500, 180))
                # Los pares llegan en plena recarga del anterior.
                app.bajar(app.raton)
                app.subir(app.raton)
                for _ in range(6 if i % 2 == 0 else 24):
                    for otra in (self.a, self.b):
                        otra.actualizar(0.016)
                    self.a.mundo.enemigos.clear()
            self.assertEqual(len(salidas), 80)

    def test_espacio_dispara_o_usa_segun_el_lugar(self):
        self.empezar()
        self.a.mundo.llevar(self.a.partida.jugadores[0], LX, LY)
        self.poner(LX, LY + 60)
        self.pasar(0.3)
        for app in (self.a, self.b):
            antes = app.disparos
            app.tecla(pygame.K_d)
            app.tecla(pygame.K_SPACE)
            app.soltar_tecla(pygame.K_SPACE)
            self.pasar(0.2)
            self.assertEqual(app.disparos - antes, 1, "una pulsación, un disparo, también en movimiento")
            app.tecla(pygame.K_SPACE)
            self.pasar(1.0)
            app.soltar_tecla(pygame.K_SPACE)
            app.soltar_tecla(pygame.K_d)
            self.assertGreaterEqual(app.disparos - antes, 5, "mantenerla dispara sin parar")
        self.a.mundo.llevar(self.a.partida.jugadores[0], *MESA_FRENTE)
        antes = self.a.disparos
        self.a.tecla(pygame.K_SPACE)
        self.assertEqual((self.a.menu, self.a.disparos), ("mesa", antes), "en zona segura, usa")

    def test_cada_uno_ve_las_balas_del_otro_una_sola_vez(self):
        self.empezar()
        self.a.mundo.llevar(self.a.partida.jugadores[0], LX, LY)
        self.poner(LX, LY + 60)
        for tira, mira in ((self.a, self.b), (self.b, self.a)):
            tira.mover((500, 180))
            tira.bajar(tira.raton)
            tira.subir(tira.raton)
            self.pasar(0.15)
            for app in (tira, mira):
                self.assertEqual([b.de for b in app.mundo.balas], [tira.partida.activo.numero])
            self.pasar(1)

    def test_los_botones_no_estorban_al_disparar(self):
        self.empezar()
        a, m = self.a, self.a.mundo
        m.llevar(a.partida.jugadores[0], LX, LY)
        self.pasar(0.1)
        a.mover(a.vista.minimapa.center)
        self.assertTrue(a.apuntando)
        a.bajar(a.raton)
        a.subir(a.raton)
        self.pasar()
        self.assertEqual((a.menu, len(m.balas)), ("", 1))
        m.llevar(a.partida.jugadores[0], *MESA_FRENTE)
        self.pasar(0.1)
        self.assertFalse(a.apuntando)
        a.bajar(a.raton)
        a.subir(a.raton)
        self.assertEqual(a.menu, "mapa", "en zona segura los botones funcionan")

    def test_las_configuraciones_del_anfitrion_llegan_al_invitado(self):
        antes = list(B.DIFICULTADES)
        self.addCleanup(lambda: B.DIFICULTADES.__setitem__(slice(None), antes))
        self.empezar()
        a, b = self.a, self.b
        a.ajustes.archivo = Path(self.carpeta.name) / "copia.py"
        a.ajustes.archivo.write_text(ARCHIVO.read_text(encoding="utf-8"), encoding="utf-8")
        self.toque(b, pygame.K_p)
        self.toque(b, pygame.K_c)
        self.assertIsNone(b.config, "un invitado no las cambia")
        self.toque(a, pygame.K_p)
        a.bajar(BOTON_AJUSTES.center)
        a.subir(BOTON_AJUSTES.center)
        self.assertTrue(a.config and a.pausa)
        for i, c in enumerate(a.ajustes.categorias.values()):
            for k, p in enumerate(c):
                if p.campo == "disparos_por_segundo":
                    a.config.categoria, a.config.fila = i, k
        self.ver()
        a.tecla(pygame.K_RIGHT)
        self.pasar(1)
        a.soltar_tecla(pygame.K_RIGHT)
        valor = a.partida.dificultad.disparos_por_segundo
        self.assertGreater(valor, antes[a.elegido].disparos_por_segundo + 1, "mantenerlo sigue subiendo")
        self.hasta(lambda: b.partida.dificultad.disparos_por_segundo == valor)
        self.pasar(1)
        self.assertEqual(a.partida.dificultad.disparos_por_segundo, valor, "al soltar se detiene")
        self.toque(a, pygame.K_ESCAPE)
        self.assertIsNone(a.config)
        self.assertIn(f"disparos_por_segundo={valor:g}", a.ajustes.archivo.read_text(encoding="utf-8"))

    def test_el_anfitrion_configura_desde_la_sala(self):
        antes = list(B.DIFICULTADES)
        self.addCleanup(lambda: B.DIFICULTADES.__setitem__(slice(None), antes))
        a, b = self.a, self.b
        a.ajustes.archivo = Path(self.carpeta.name) / "copia.py"
        a.ajustes.archivo.write_text(ARCHIVO.read_text(encoding="utf-8"), encoding="utf-8")
        self.toque(b, pygame.K_o)
        b.bajar(salas.CONFIGURAR.center)
        b.subir(salas.CONFIGURAR.center)
        self.assertIsNone(b.config, "un invitado no las cambia")
        a.bajar(salas.CONFIGURAR.center)
        a.subir(salas.CONFIGURAR.center)
        self.assertIsNotNone(a.config)
        for i, c in enumerate(a.ajustes.categorias.values()):
            for k, p in enumerate(c):
                if p.campo == "disparos_por_segundo":
                    a.config.categoria, a.config.fila = i, k
        self.toque(a, pygame.K_RIGHT)
        self.pasar(1)
        self.assertEqual((b.pantalla, len(a.red.nombres())), ("sala", 2), "la sala sigue conectada")
        valor = B.DIFICULTADES[a.elegido].disparos_por_segundo
        self.assertGreater(valor, antes[a.elegido].disparos_por_segundo)
        self.toque(a, pygame.K_ESCAPE)
        self.assertEqual((a.config, a.pantalla), (None, "sala"))
        self.assertIn(f"disparos_por_segundo={valor:g}", a.ajustes.archivo.read_text(encoding="utf-8"))
        self.toque(a, pygame.K_RETURN)
        self.hasta(lambda: b.pantalla == "jornada")
        self.assertEqual([x.partida.dificultad.disparos_por_segundo for x in (a, b)], [valor, valor])

    def test_menus_y_mapa(self):
        self.empezar()
        for app in (self.a, self.b):
            self.toque(app, pygame.K_TAB)
            for pagina in range(len(menus.PAGINAS)):
                self.assertEqual(app.pagina, pagina)
                app.dibujar(self.lienzo)
                app.rueda(-3)
                self.assertEqual(app.desliza, min(app.tope, 78))
                if app.tope:
                    app.bajar((menus.RIEL.centerx, menus.RIEL.bottom - 2))
                    self.assertEqual(app.desliza, app.tope, "la barra lleva hasta el final")
                    app.subir(app.raton)
                    app.mover((menus.RIEL.centerx, menus.RIEL.y))
                    self.assertEqual(app.desliza, app.tope, "soltada, la barra no sigue al mouse")
                app.dibujar(self.lienzo)
                self.toque(app, pygame.K_TAB)
            self.toque(app, pygame.K_m)
            self.assertEqual(app.menu, "mapa")
            app.dibujar(self.lienzo)
            app.bajar(vista_mapa._fila(0, 1).center)
            app.subir(app.raton)
            self.assertEqual(app.seguido, 0)
            app.dibujar(self.lienzo)
            self.toque(app, pygame.K_m)
            self.assertEqual(app.menu, "")
            app.dibujar(self.lienzo)

    def test_salir_al_menu_desde_la_pausa(self):
        self.empezar()
        self.toque(self.b, pygame.K_p)
        self.ver()
        self.toque(self.b, pygame.K_x)
        self.assertEqual((self.b.pantalla, self.b.red, self.b.pausa), ("inicio", None, False))
        self.hasta(lambda: len(self.a.partida.jugadores) == 1)
        self.assertEqual(self.a.partida.fase, "jornada")

    def test_caben_cinco(self):
        otros = [App() for _ in range(4)]
        for app in otros:
            self.addCleanup(app.cerrar)
            app.unirse(self.puerto)
        for _ in range(200):
            self.pasar()
            for app in otros:
                app.actualizar(CUADRO)
        self.assertEqual(len(self.a.red.nombres()), B.JUGADORES_MAX)
        self.assertEqual(sum("llena" in app.mensaje for app in otros), 1)
        self.assertEqual(len({n for _, n in self.a.red.nombres()}), B.JUGADORES_MAX, "nombres repetidos")
        self.ver()
        self.toque(self.a, pygame.K_RETURN)
        for _ in range(120):
            self.pasar(quieto=False)
            for app in otros:
                app.actualizar(CUADRO)
        self.ver()
        self.assertEqual(len(self.b.partida.jugadores), B.JUGADORES_MAX)

    def test_basura_por_la_red_no_afecta_la_partida(self):
        self.empezar()
        azar = random.Random(2)
        comprime = lambda v: (lambda d: struct.pack(">I", len(d)) + d)(zlib.compress(json.dumps(v).encode()))  # noqa: E731
        hola = comprime(["hola", VERSION, "Eva"])
        ataques = [
            b"GET / HTTP/1.1\r\n\r\n", struct.pack(">I", 2**31) + b"x", azar.randbytes(5000),
            comprime(["hola", 99, "x"]), comprime({"a": 1}), comprime([]), comprime([[["x"]]]),
            struct.pack(">I", 40_000)[:4] + zlib.compress(b"0" * 10**7)[:12_000],
            hola + comprime(["entrada", 1, 0, 1, [math.nan] * 6, [True] * 3, []]), hola + comprime(["entrada", 1, 0, 1, [1e300] * 6, [True] * 3, []]),
            hola + comprime(["entrada", 1, 0, 1, [5e5] * 6, [True] * 3, [[5e5, 0, 0]] * 8]), hola + comprime(["entrada", 1, 0, 1, [0] * 6, [True] * 3, [[1]]]),
            hola + comprime(["entrada", 1, 10**9, "x", [0] * 6, 1, 1]), hola + comprime(["sigo", "x"]),
            hola + comprime(["orden", 1, "usar", {"a": 1}]), hola + comprime(["orden", 1, "__class__", []]),
            hola + comprime(["foto", 1]), hola + comprime(["orden"]), hola + b"\0\0\0\5hola!",
        ]
        for datos in ataques:
            with socket.create_connection(("127.0.0.1", self.puerto)) as s:
                s.sendall(datos)
                for _ in range(12):
                    self.pasar()
                    time.sleep(0.0005)
        self.pasar(0.5)
        self.assertEqual((self.a.pantalla, self.b.pantalla, self.a.partida.fase), ("jornada", "jornada", "jornada"))
        self.assertEqual([j.nombre for j in self.a.partida.jugadores], ["Lía", "Max"])
        self.assertTrue(math.isfinite(self.max.x))


if __name__ == "__main__":
    unittest.main()
