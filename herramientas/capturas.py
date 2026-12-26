"""Juega un recorrido completo sin ventana, lo verifica y guarda capturas en capturas/.

Uso: python -m herramientas.capturas
"""

import math
import os
import time
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame  # noqa: E402

from juego import balance as B  # noqa: E402
from juego import vista_menus as menus  # noqa: E402
from juego.app import BOTON, BOTON_MENU, CINE, App, tarjeta  # noqa: E402
from juego.nucleo.enemigos import Enemigo  # noqa: E402
from juego.nucleo.mapa import COFRE_FRENTE, MESA_FRENTE  # noqa: E402
from juego.nucleo.medicina import ENFERMEDADES, Enfermedad  # noqa: E402
from juego.nucleo.modelo import Lente  # noqa: E402
from juego.nucleo.mundo import Evento, Objeto  # noqa: E402
from juego.vista_jornada import BOTON_DORMIR, casilla  # noqa: E402
from pruebas.piloto import Piloto  # noqa: E402

CUADRO = 1 / 60
# Un sitio despejado del mapa, para las escenas con microbios.
LX, LY = 352, 1968
SALIDA = Path(__file__).parent.parent / "capturas"


def main() -> None:
    pygame.display.init()
    pygame.display.set_mode(B.LIENZO)
    SALIDA.mkdir(exist_ok=True)
    for vieja in SALIDA.glob("*.png"):
        vieja.unlink()
    lienzo, app = pygame.Surface(B.LIENZO), App(semilla=7)

    def pasar(segundos):
        for _ in range(round(segundos / CUADRO)):
            app.actualizar(CUADRO)

    def foto(nombre):
        app.dibujar(lienzo)
        pygame.image.save(pygame.transform.scale(lienzo, (B.LIENZO[0] * 2, B.LIENZO[1] * 2)), SALIDA / f"{nombre}.png")

    def pulsar(r=BOTON):
        app.bajar(r.center)
        app.subir(r.center)
        pasar(1)

    def cumplir_dia(limite=1500):
        """El piloto decide y la app ejecuta, incluidas las escenas del ojo."""
        piloto, t = Piloto(app.mundo, True), 0.0
        usar = app.mundo.usar

        def interceptar(o):
            app.mundo.usar = usar
            app._usar()

        while app.pantalla == "jornada" and app.fin is None and t < limite and app.partida.fase == "jornada":
            if app.cine:
                app.actualizar(CUADRO)
            elif piloto.terminado():
                break
            else:
                app.mundo.usar = interceptar
                piloto.paso()
                app.mundo.usar, app.menu = usar, ""
                direccion = app.mundo.direccion
                if not app.cine:
                    app.mundo.avanzar(CUADRO)
                    app._eventos()
                    app.vista.actualizar(app.mundo, CUADRO)
                    app.efectos.actualizar(CUADRO)
                    app.tiempo += CUADRO
                    app.mundo.direccion = direccion
            if app.partida.mano:
                # El recorrido revisa pantallas, no habilidad: los lentes llegan limpios.
                app.partida.mano.contaminacion = min(app.partida.mano.contaminacion, 2)
            app.partida.vida = max(app.partida.vida, 40)
            t += CUADRO
        assert t < limite, "el piloto no terminó el día"
        app.teclas.clear()

    def dormir():
        app.bajar(BOTON_DORMIR.center)
        pasar(0.3)
        assert app.sueno > 0 and app.partida.fase == "jornada", "se durmió sin mantener el botón"
        pasar(2)
        app.subir(BOTON_DORMIR.center)
        assert app.pantalla == "resumen", app.pantalla

    pasar(0.5)
    foto("01-inicio")
    pulsar(tarjeta(1))
    assert app.partida.dificultad is B.DIFICULTADES[1]
    pasar(0.6)
    m = app.mundo
    # Un solo paciente y sin más pedidos: el recorrido necesita saber qué toca hacer.
    app.partida.pedidos = 0
    paciente = app.partida.personas[0]
    del app.partida.personas[1:]
    paciente.pedido, paciente.estado, paciente.hecho = "guardar", "puesto", False
    foto("02-ojos")
    # Mover con teclado hasta el ojo y sacar el lente con el botón.
    m.x, m.y = app.mapa.ojos[0].hueco("derecho")
    app.tecla(pygame.K_e)
    app.soltar_tecla(pygame.K_e)
    assert app.cine
    for nombre, parte in (("03-espejo", 0.06), ("04-retrato", 0.16), ("05-dedos", 0.47), ("06a-pellizco", 0.62), ("06b-levanta", 0.80)):
        pasar(CINE * parte - app.t_cine)
        foto(nombre)
    pasar(CINE)
    assert app.partida.mano and not app.cine
    # Con tareas pendientes, T no duerme: avisa cuántas faltan.
    app.tecla(pygame.K_t)
    pasar(1)
    foto("06c-faltan-tareas")
    app.soltar_tecla(pygame.K_t)
    assert app.partida.fase == "jornada" and app.sueno == 0
    y = m.y
    app.tecla(pygame.K_s)
    pasar(0.6)
    assert m.y > y + 40, "el teclado no mueve"
    app.tecla(pygame.K_LSHIFT)
    pasar(0.4)
    assert m.corriendo and m.estamina < 1, "Shift no hace correr"
    foto("06d-correr")
    app.soltar_tecla(pygame.K_LSHIFT)
    app.soltar_tecla(pygame.K_s)

    # Una bacteria de cada tipo alrededor del lente, en pleno suelo.
    m.x, m.y = LX, LY
    otros, m.enemigos = m.enemigos, []
    for i, tipo in enumerate(B.MICROBIOS):
        x, y = ((LX - 170, LY - 40), (LX - 110, LY - 140), (LX + 140, LY - 130), (LX + 190, LY), (LX + 50, LY - 110))[i]
        m.enemigos.append(Enemigo(tipo, x, y, (x, y), estado="normal", reloj=0.9))
    app.vista.centrar(m)
    for i in range(1, 4):
        pasar(0.55)
        foto(f"07-bacterias-{i}")
    m.enemigos = otros
    m.x, m.y = app.mapa.estuches[0].hueco("derecho")
    app.vista.centrar(m)
    pasar(0.2)
    app.tecla(pygame.K_e)
    pasar(0.3)
    foto("08-lado-equivocado")
    assert app.partida.mano and app.partida.racha == 1
    # Limpiar el lente en vivo, con Q.
    app.partida.mano.contaminacion, app.partida.frasco = 50.0, 40.0
    app.tecla(pygame.K_q)
    pasar(0.5)
    foto("09-limpiar-lente")
    app.soltar_tecla(pygame.K_q)
    assert app.partida.mano.contaminacion < 35 and app.partida.frasco < 30
    cumplir_dia()
    pasar(0.2)
    foto("10-dormir")
    dormir()
    foto("11-resumen")
    pulsar()
    assert app.pantalla == "jornada" and app.partida.dia == 2
    app.partida.pedidos = 2
    cumplir_dia()

    # Laboratorio: se arma la mezcla con el mouse y con el teclado, guiándose por el recetario.
    def toque(k):
        app.tecla(k)
        app.soltar_tecla(k)

    def arrastrar(desde, hasta):
        app.bajar(desde)
        app.mover(hasta)
        app.subir(hasta)

    m, p = app.mundo, app.partida
    m.x, m.y = MESA_FRENTE[0] - 30, MESA_FRENTE[1] + 40
    app.vista.centrar(m)
    p.inventario.items = ["phmb", "borico", "sal", "ciprofloxacino", "natamicina", "edta"]
    p.mesa.estante.clear()
    p.mesa.mezcla.clear()
    p.mesa.encargo, p.frasco = None, 10.0
    pasar(0.4)
    foto("18-laboratorio")
    m.x, m.y = MESA_FRENTE
    toque(pygame.K_e)
    assert app.menu == "mesa"
    foto("18-mesa-1-saludo")
    casillas = menus.casillas_inventario(p.inventario.espacios)
    arrastrar(casillas[5].center, menus.CASILLAS_ESTANTE["edta"].center)
    arrastrar(casillas[0].center, menus.CASILLAS_MEZCLA[0].center)
    arrastrar(casillas[0].center, casillas[0].center)
    assert p.mesa.mezcla == ["phmb", "borico"] and p.mesa.estante["edta"] == 1, p.mesa
    toque(pygame.K_2)
    toque(pygame.K_e)
    foto("18-mesa-2-equivocada")
    assert app.dicho == menus.FALLO and len(p.mesa.mezcla) == 3
    app.bajar(menus.CASILLAS_MEZCLA[2].center)
    app.mover((400, 120))
    foto("18-mesa-3-arrastra")
    app.subir(casillas[1].center)
    toque(pygame.K_TAB)
    assert app.menu == "fichas" and app.pagina == menus.PAGINA_RECETAS
    foto("18-mesa-4-recetario")
    toque(pygame.K_ESCAPE)
    assert app.menu == "mesa"
    toque(pygame.K_1)
    p.preparadas = 0
    app.bajar(menus.BOTON_MEZCLAR.center)
    app.subir(menus.BOTON_MEZCLAR.center)
    assert p.mesa.encargo == "solucion" and not p.mesa.listo
    # Al acertar se cierra el menú y Boris lo prepara recorriendo el laboratorio.
    assert app.menu == ""
    vistos = []
    while not p.mesa.listo:
        pasar(0.1)
        if m.boris.usa and vistos[-1:] != [m.boris.usa]:
            vistos.append(m.boris.usa)
            pasar(0.2)
            foto(f"18-prepara-{len(vistos)}-{m.boris.usa}")
            if len(vistos) == 2:
                toque(pygame.K_e)
                foto("18-mesa-5-mezclando")
                toque(pygame.K_ESCAPE)
    foto("18-prepara-5-listo")
    toque(pygame.K_e)
    assert "solucion" in p.inventario.items and p.mesa.encargo is None
    # En el mapa: elegir con clic, usar con otro clic y soltar arrastrando afuera.
    n = p.inventario.items.index("solucion")
    lugar = casilla(n, p.inventario.espacios).center
    p.inventario.elegido = 0
    arrastrar(lugar, lugar)
    assert p.inventario.elegido == n and p.frasco == 10
    arrastrar(lugar, lugar)
    assert "solucion" not in p.inventario.items and p.frasco == 10 + p.dificultad.ml_por_tarea * len(p.personas)
    antes = len(p.inventario.items)
    arrastrar(casilla(0, p.inventario.espacios).center, (320, 200))
    assert len(p.inventario.items) == antes - 1 and m.objetos[-1].suelto
    m.objetos.pop()
    app.teclas.clear()

    # Enfermedades: los cuatro niveles de cada una, y las fichas.
    paciente = p.personas[0]
    antes = paciente.cara, paciente.estado, m.enemigos
    lentes = {o: h.lente for o, h in paciente.ojos.items()}
    m.enemigos = []
    for i, tipo in enumerate(ENFERMEDADES):
        for nivel in range(1, 5):
            paciente.cara, paciente.estado = ((3, 6, 8, 0), (4, 7, 9, 1), (5, 8, 6, 2), (10, 12, 14, 11), (11, 13, 15, 10))[i][nivel - 1], "puesto"
            paciente.enfermedad = Enfermedad(tipo, nivel, 2)
            for o, h in paciente.ojos.items():
                h.lente = Lente(o, h.receta)
            m.x, m.y = app.mapa.ojos[paciente.puesto].hueco("derecho")
            app.vista.centrar(m)
            app.vista.y -= 60
            app.tiempo = 1.0
            foto(f"19-{tipo}-{nivel}-espejo")
            app.tecla(pygame.K_e)
            app.soltar_tecla(pygame.K_e)
            for nombre, parte in (("retrato", 0.16), ("ojo", 0.47)):
                pasar(CINE * parte - app.t_cine)
                foto(f"19-{tipo}-{nivel}-{nombre}")
            app.cine = None
    # Se cura a un paciente que no pide nada.
    for h in paciente.ojos.values():
        h.lente = None
    p.enfermar(paciente, "bacteria", 1)
    paciente.enfermedad.dosis = 1
    p.inventario.items = ["antibiotico"]
    m.x, m.y = app.mapa.ojos[paciente.puesto].frente
    foto("20-curar")
    app.tecla(pygame.K_e)
    app.soltar_tecla(pygame.K_e)
    assert paciente.enfermedad is None and p.inventario.items == []
    pasar(0.2)
    foto("20-curado")
    paciente.cara, paciente.estado, m.enemigos = antes
    for o, h in paciente.ojos.items():
        h.lente = lentes[o]

    # Perros y gatos: en el espejo y en la escena del ojo.
    m, paciente = app.mundo, app.partida.personas[0]
    guardado = paciente.cara, paciente.estado, m.enemigos
    m.enemigos = []
    for cara in (*B.PERROS, *B.GATOS):
        paciente.cara, paciente.estado = cara, "puesto"
        for o, h in paciente.ojos.items():
            h.lente = Lente(o, h.receta)
        m.x, m.y = app.mapa.ojos[paciente.puesto].hueco("derecho")
        app.vista.centrar(m)
        app.vista.y -= 60
        app.tiempo = 1.0
        foto(f"17-mascota-{cara}-espejo")
        app.tecla(pygame.K_e)
        app.soltar_tecla(pygame.K_e)
        assert app.cine
        for nombre, parte in (("retrato", 0.16), ("ojo", 0.47), ("levanta", 0.80)):
            pasar(CINE * parte - app.t_cine)
            foto(f"17-mascota-{cara}-{nombre}")
        app.cine = None
    for o, h in paciente.ojos.items():
        h.lente = lentes[o]
    paciente.cara, paciente.estado, m.enemigos = guardado

    # Disparar con el mouse, juntar mucina, hacer una vida y guardarla en el cofre.
    m, p = app.mundo, app.partida
    guardado = m.enemigos, m.objetos
    p.dificultad = replace(p.dificultad, esquivar=0, huir=0)
    m.x, m.y = LX, LY
    m.objetos, m.enemigos = [], [Enemigo("estafilococo", LX + 120, LY - 40, (LX + 120, LY - 40), estado="normal", pausa=99), Enemigo("ameba", LX - 130, LY - 80, (LX - 130, LY - 80), estado="normal", pausa=99, heridas=12)]
    e = m.enemigos[0]
    app.vista.centrar(m)
    p.inventario.items = ["mucina", "vida", "sal"]
    for i in range(240):
        app.mover((round(e.x - app.vista.x), round(e.y - app.vista.y)))
        if i == 0:
            app.bajar(app.raton)
        m.inmunidad = 9
        pasar(CUADRO)
        if e.heridas == 2 and e.estado != "foto":
            foto("22-disparar")
            e.estado = "foto"
        if e not in m.enemigos:
            break
    app.subir(app.raton)
    assert e not in m.enemigos and e.heridas == p.dificultad.disparos_para_matar
    m.objetos = m.objetos or [Objeto("mucina", e.x, e.y)]
    pasar(0.1)
    foto("22-mucina")
    m.enemigos.clear()
    m.x, m.y = COFRE_FRENTE
    p.cofre, p.inventario.elegido = 2, 1
    app.vista.centrar(m)
    foto("23-cofre-guardar")
    toque(pygame.K_e)
    assert p.cofre == 3 and "vida" not in p.inventario.items
    pasar(0.1)
    foto("23-cofre-sacar")
    m.x, m.y = MESA_FRENTE
    toque(pygame.K_e)
    foto("23-mesa")
    toque(pygame.K_TAB)
    foto("23-recetario")
    toque(pygame.K_ESCAPE)
    toque(pygame.K_ESCAPE)
    assert app.menu == ""
    m.enemigos, m.objetos = guardado

    # Pausa: cualquier tecla sigue.
    toque(pygame.K_p)
    assert app.pausa
    foto("24-pausa")
    toque(pygame.K_SPACE)
    assert not app.pausa and app.pantalla == "jornada"

    # Los tres jefes, cada uno con su truco.
    m.enemigos, m.objetos = [], [Objeto("phmb", LX + 120, LY - 80), Objeto("mucina", LX - 100, LY - 80)]
    m.x, m.y = LX, LY
    app.vista.centrar(m)
    app.partida.vida = 100
    for i, tipo in enumerate(B.JEFES):
        x, y = ((LX - 210, LY + 10), (LX + 180, LY), (LX - 150, LY - 100))[i]
        e = Enemigo(tipo, x, y, (x, y), estado="normal", reloj=0.2)
        m.enemigos, m.x, m.y, m.mira = [e], LX, LY, (0.0, 1.0)
        m.eventos.append(Evento("jefe", x, y, tipo))
        for j in range(1, 4):
            if tipo == "ameba" and j == 3:
                m.mira = (e.x - m.x, e.y - m.y)
                m.mira = (1.0 if m.mira[0] > 0 else -1.0, 0.0)
            pasar(0.65 if j == 1 else 0.55)
            foto(f"12-{tipo}-{j}")
        m.inmunidad = 0

    # Día avanzado: todos los pacientes, microbios al máximo y dos jefes.
    app.pantalla = "inicio"
    app._jornada()
    app.partida.fase, app.partida.dia, app.pantalla, app.partida.vida = "resumen", 12, "resumen", 28
    app._jornada()
    for i, p in enumerate(app.partida.personas):
        p.contaminacion = (12, 95, 47, 66, 88, 3)[i % 6]
    m = app.mundo
    assert len(m.jefes) == 2
    m.x, m.y = app.mapa.estuches[1].frente
    app.vista.centrar(m)
    for i, tipo, nivel in ((0, "bacteria", 3), (2, "hongo", 2), (4, "ameba", 4)):
        app.partida.enfermar(app.partida.personas[i], tipo, nivel)
    pasar(1)
    foto("13-dia-13")
    reloj = app.partida.mesa.falta, m.x
    app.tecla(pygame.K_TAB)
    app.soltar_tecla(pygame.K_TAB)
    pasar(0.5)
    for i in range(len(menus.PAGINAS)):
        foto(f"21-fichas-{i + 1}")
        app.rueda(-9)
        foto(f"21-fichas-{i + 1}b")
        app.tecla(pygame.K_TAB)
    app.tecla(pygame.K_m)
    foto("21-mapa")
    app.tecla(pygame.K_DOWN)
    foto("21-mapa-camino")
    app.tecla(pygame.K_m)
    app.tecla(pygame.K_p)
    app.tecla(pygame.K_c)
    for i in range(len(app.ajustes.categorias)):
        foto(f"26-configuraciones-{i + 1:02}")
        app.tecla(pygame.K_TAB)
    app.tecla(pygame.K_ESCAPE)
    app.tecla(pygame.K_p)
    app.teclas.clear()
    assert app.menu == "" and reloj == (app.partida.mesa.falta, m.x)
    m._reloj_jefe = 0
    t = time.perf_counter()
    for _ in range(300):
        app.actualizar(CUADRO)
        app.dibujar(lienzo)
    print(f"Con {len(m.enemigos)} microbios y 2 jefes: {(time.perf_counter() - t) / 300 * 1000:.1f} ms por cuadro (límite 16.7)")
    app.partida.golpear(500, "el jefe Superfago")
    pasar(3)
    assert app.pantalla == "derrota", app.pantalla
    foto("14-sin-vida")
    pulsar()
    app.tecla(pygame.K_RIGHT)
    assert app.elegido == 2
    pulsar(tarjeta(2))
    assert app.partida.dia == 1 and app.partida.dificultad is B.DIFICULTADES[2] and app.partida.vida == B.VIDA_MAX

    # Límite del lente: aviso y derrota.
    m, p = app.mundo, app.partida
    p.mano = Lente("izquierdo", p.personas[0].ojos["izquierdo"].receta)
    m.x, m.y = LX, LY
    app.vista.centrar(m)
    p.mano.contaminacion = B.LENTE_LIMITE - 8
    foto("15-lente-aviso")
    m._golpe(20, m.x, m.y, "un estreptococo")
    pasar(3)
    assert app.pantalla == "derrota" and p.titulo_derrota == "Lente perdido", app.pantalla
    foto("16-lente-perdido")
    # Desde la pausa se vuelve al menú, sin que el mismo clic elija otra cosa, y se puede empezar de nuevo.
    pulsar()
    pulsar(tarjeta(0))
    assert app.pantalla == "jornada"
    toque(pygame.K_p)
    pulsar(BOTON_MENU)
    assert app.pantalla == "inicio" and not app.pausa and app.partida is None
    foto("25-menu")
    pulsar(tarjeta(1))
    assert app.pantalla == "jornada" and app.partida.dia == 1
    print("Recorrido completo sin errores.")


if __name__ == "__main__":
    main()
