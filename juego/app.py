"""Pantallas, entrada y paso de una a otra. Todo se dibuja en un lienzo de 640 x 360."""

import math
import random

import pygame

from . import balance as B
from . import vista_mapa
from . import vista_menus as menus
from . import vista_sala as salas
from .ajustes import CANTIDAD, Ajustes
from .arte import objetos, ojo_gigante
from .arte import paleta as P
from .arte.fuente import escribir, partir
from .efectos import Efectos
from .nucleo.contaminacion import estado_de, limitar, mostrar
from .nucleo.mapa import Mapa
from .nucleo.mundo import Evento, Mundo, Opcion
from .nucleo.ordenes import ejecutar, pedido
from .nucleo.partida import Partida
from .nucleo.medicina import ENFERMEDADES, MEZCLA_MINIMA, NIVELES, QUIMICOS, receta_de
from .red.anfitrion import Anfitrion, limpiar_nombre
from .red.canal import PUERTO, mi_direccion
from .red.invitado import Invitado
from .vista_ajustes import VistaAjustes
from .vista_jornada import BOTON_DORMIR, BOTON_LIMPIAR, BOTON_USAR, VistaJornada, casilla

W, H = B.LIENZO
CX = W // 2
FUNDIDO = 0.35
CINE = 3.2
# Partes de la escena: acercamiento al espejo y retrato, antes del ojo gigante.
ACERCA, RETRATO = 0.09, 0.30
BOTON = pygame.Rect(CX - 80, 304, 160, 34)
# Pausa. Caen donde el inicio no tiene botones: soltar el clic ahí no elige nada.
BOTON_SEGUIR, BOTON_AJUSTES, BOTON_MENU = (pygame.Rect(CX - 100, 152 + i * 32, 200, 24) for i in range(3))
BOTON_CONFIGURAR = pygame.Rect(12, 10, 136, 22)
BOTON_COOPERATIVO = pygame.Rect(W - 148, 10, 136, 22)
TECLAS = {
    (-1, 0): (pygame.K_a, pygame.K_LEFT), (1, 0): (pygame.K_d, pygame.K_RIGHT),
    (0, -1): (pygame.K_w, pygame.K_UP), (0, 1): (pygame.K_s, pygame.K_DOWN),
}
CORRER = {pygame.K_LSHIFT, pygame.K_RSHIFT}
USAR = (pygame.K_e, pygame.K_SPACE, pygame.K_RETURN)


def tarjeta(i: int) -> pygame.Rect:
    """Botón de cada dificultad en el inicio."""
    return pygame.Rect(26 + i * 200, 262, 188, 82)


class App:
    def __init__(self, semilla: int | None = None, depurar: bool = False) -> None:
        self.semilla, self.depurar = semilla, depurar
        self.mapa = Mapa()
        self.vista = VistaJornada(self.mapa)
        ojo_gigante.preparar()
        self.tiempo = 0.0
        # Segundos por cuadro, promediados: distinguen una red lenta de un computador lento.
        self.cuadro = 1 / 60
        self.pantalla = "inicio"
        self.partida: Partida | None = None
        self.mundo: Mundo | None = None
        self.efectos = Efectos()
        self.siguiente = None
        self.fundido = FUNDIDO
        self.pausa = False
        # Menú abierto: "", "fichas" y "mapa" (detienen el juego) o "mesa" (el mundo sigue).
        self.menu, self.pagina, self.desde_mesa = "", 0, False
        # Cuánto bajó la página de las fichas, cuánto puede bajar y si se arrastra su barra.
        self.desliza = self.tope = 0.0
        self.barra = False
        # Paciente elegido en el mapa (su puesto), y la pantalla de configuraciones si está abierta.
        self.seguido: int | None = None
        self.ajustes, self.config = Ajustes(), None
        self.config_recien = False
        # Lo que dice Boris; lo que se arrastra (zona, posición, ítem) y dónde se tomó.
        self.dicho, self.arrastre, self.agarre = menus.SALUDO, None, (0, 0)
        self.fin: float | None = None
        self.teclas: set[int] = set()
        self.raton = self._raton_previo = (0, 0)
        # Mantiene el clic de disparar, y si hubo un clic que aún no se atiende.
        self.presionado = self.clic = False
        # Con --debug: clics y pulsaciones de espacio que llegaron al juego, y disparos que salieron.
        self.pedidos_disparo = self.disparos = 0
        # Escena del ojo: opción en curso y tiempo transcurrido.
        self.cine: Opcion | None = None
        self.t_cine = 0.0
        # Dificultad marcada en el inicio, botón que mantiene el mouse y avance del botón de dormir.
        self.elegido = 1
        self.apretado = ""
        self.sueno = 0.0
        # Lente que se ve en la escena del ojo: en cooperativo otro puede llevárselo mientras tanto.
        self.lente_cine = None
        # Cooperativo: Anfitrion, Invitado o None. Lo que se escribe para conectarse y el último mensaje.
        self.red: Anfitrion | Invitado | None = None
        self.eventos_de_red: list[Evento] = []
        self.textos, self.campo, self.mensaje = {"nombre": "", "direccion": ""}, "nombre", ""
        self.direccion = ""

    # --- Cooperativo ---

    @property
    def escribiendo(self) -> bool:
        return self.pantalla == "cooperativo"

    def escribir(self, texto: str) -> None:
        if self.escribiendo and not self.red:
            permitidas = " -" if self.campo == "nombre" else ".:-"
            limpio = "".join(c for c in texto if c.isalnum() or c in permitidas)
            self.textos[self.campo] = (self.textos[self.campo] + limpio)[:salas.LARGO[self.campo]]

    def crear(self, puerto: int = PUERTO) -> None:
        try:
            self.red = Anfitrion(self.textos["nombre"], puerto)
        except OSError:
            self.mensaje = "No se pudo crear: quizá ya hay una partida abierta en este computador."
            return
        self.direccion, self.mensaje = mi_direccion(), ""
        self.ir_a_sala()

    def unirse(self, puerto: int = PUERTO) -> None:
        try:
            self.red = Invitado(limpiar_nombre(self.textos["nombre"]), self.textos["direccion"].strip() or "127.0.0.1", puerto)
            self.mensaje = "Conectando..."
        except OSError:
            self.mensaje = "Esa dirección no existe. Es algo como 192.168.0.12"

    def abandonar(self, mensaje: str = "", pantalla: str = "cooperativo") -> None:
        """Corta la conexión y vuelve."""
        self.cerrar()
        self._limpiar_pantalla(pantalla)
        self.mensaje = mensaje

    def cerrar(self) -> None:
        self.ajustes.guardar()
        if self.red:
            self.red.cerrar()
            self.red = None

    def ir_a_sala(self) -> None:
        if self.pantalla != "sala":
            self._limpiar_pantalla("sala")

    def _limpiar_pantalla(self, pantalla: str) -> None:
        self.pantalla, self.partida, self.mundo = pantalla, None, None
        self.siguiente, self.fin, self.cine, self.menu, self.pausa = None, None, None, "", False
        self.arrastre, self.desde_mesa, self.presionado, self.apretado = None, False, False, ""
        self.config, self.barra, self.seguido = None, False, None
        self.fundido = FUNDIDO
        self.teclas.clear()
        self.eventos_de_red.clear()

    @property
    def apuntando(self) -> bool:
        """Se ve la mira en vez del cursor: en el mapa, cuando se puede disparar. Sobre un botón vuelve el cursor."""
        return (
            self.pantalla == "jornada" and not self._boton_en(self.raton) and not (self.menu or self.cine or self.pausa or self.arrastre or self.config) and self.fin is None
            and self.mundo.puede_disparar()
        )

    @property
    def _es_invitado(self) -> bool:
        return self.red is not None and not self.red.es_anfitrion

    def orden(self, nombre: str, *args):
        """Acción del jugador. Un invitado la adelanta en su copia y se la pide al anfitrión, que tiene la última palabra."""
        if not self._es_invitado:
            return ejecutar(self.mundo, self.partida.activo, nombre, list(args))
        # Dormir depende de todos: no se adelanta.
        hecho = nombre == "listo" or ejecutar(self.mundo, self.partida.activo, nombre, list(args))
        self.mundo.eventos.clear()
        self.red.ordenar(nombre, list(args))
        return hecho

    def _tecla_sala(self, k: int) -> None:
        if k == pygame.K_ESCAPE:
            self.abandonar(pantalla="inicio" if self.pantalla == "cooperativo" else "cooperativo")
        elif self.pantalla == "cooperativo":
            if self.red:
                return
            if k == pygame.K_BACKSPACE:
                self.textos[self.campo] = self.textos[self.campo][:-1]
            elif k == pygame.K_TAB or k == pygame.K_RETURN and self.campo == "nombre":
                self.campo = "direccion" if self.campo == "nombre" else "nombre"
            elif k == pygame.K_RETURN:
                self.unirse()
        elif self.red.es_anfitrion:
            if k in (*TECLAS[-1, 0], *TECLAS[1, 0]):
                self.elegido = max(0, min(len(B.DIFICULTADES) - 1, self.elegido + (1 if k in TECLAS[1, 0] else -1)))
            elif k == pygame.K_o:
                self.configurar()
            elif k in USAR:
                self._ir(self._jornada)

    def _clic_sala(self, pos) -> None:
        if salas.VOLVER.collidepoint(pos):
            self._tecla_sala(pygame.K_ESCAPE)
        elif self.pantalla == "cooperativo":
            if self.red:
                return
            self.campo = next((c for c, r in salas.CAMPOS.items() if r.collidepoint(pos)), self.campo)
            if salas.CREAR.collidepoint(pos):
                self.crear()
            elif salas.UNIRSE.collidepoint(pos):
                self.unirse()
        elif self.red.es_anfitrion:
            for i in range(len(B.DIFICULTADES)):
                if salas.tarjeta_sala(i).collidepoint(pos):
                    self.elegido = i
            if salas.CONFIGURAR.collidepoint(pos):
                self.configurar()
            elif salas.EMPEZAR.collidepoint(pos):
                self._ir(self._jornada)

    # --- Entrada ---

    def bajar(self, pos) -> None:
        self.raton = pos
        if self.config:
            self._ajustado(self.config.clic(pos))
        elif self.pausa:
            if BOTON_AJUSTES.collidepoint(pos):
                self.configurar()
                return
            if BOTON_MENU.collidepoint(pos):
                self.abandonar(pantalla="inicio")
            self.pausa = False
        elif self.cine:
            self._saltar_cine()
        elif self.menu:
            self._clic_menu(pos)
        elif self.pantalla == "jornada":
            elegida, boton = self._casilla_en(pos), self._boton_en(pos)
            if boton == "mapa":
                self._abrir("mapa")
            elif boton == "casilla":
                # Segundo clic sobre lo elegido: usar. Arrastrarlo afuera: dar o soltar.
                inv = self.partida.inventario
                self.arrastre, self.agarre = ("mundo", inv.elegido == elegida, inv.pilas()[elegida][0]), pos
                self.orden("elegir", elegida)
            elif boton == "usar":
                self.apretado = "usar"
                self._usar()
            elif boton == "limpiar":
                self.apretado = "limpiar"
            elif boton == "dormir":
                if self.red:
                    self.orden("listo", "jornada")
                else:
                    self.apretado = "dormir"
            else:
                self.presionado = True
                self._gatillo()

    def _gatillo(self) -> None:
        """Un clic, o la barra espaciadora: macOS ignora los toques del trackpad mientras hay teclas apretadas."""
        self.clic = True
        self.pedidos_disparo += 1
        if self.partida.activo.en_pie and not self.mundo.puede_disparar():
            texto = "Con un lente no puedes disparar" if self.partida.mano else "En zona segura no puedes disparar"
            self.efectos.flotar(texto, self.mundo.x, self.mundo.y - 40, P.NARANJA)

    def _boton_en(self, pos) -> str:
        """Qué hay bajo el mouse durante la jornada.

        Fuera de las zonas seguras, y sin un lente, solo cuenta el inventario: los demás botones estorbarían al disparar.
        """
        if self._casilla_en(pos) is not None:
            return "casilla"
        if self.mundo.puede_disparar():
            return ""
        if self.vista.minimapa.collidepoint(pos):
            return "mapa"
        if BOTON_USAR.collidepoint(pos) and self.mundo.opcion():
            return "usar"
        if BOTON_LIMPIAR.collidepoint(pos) and self.mundo.limpieza():
            return "limpiar"
        return "dormir" if BOTON_DORMIR.collidepoint(pos) and self.partida.puede_terminar() else ""

    def mover(self, pos) -> None:
        self.raton = pos
        if self.barra and self.tope:
            self.desliza = menus.desliza_en(pos[1], self.tope)

    def rueda(self, pasos: float) -> None:
        """Rueda del mouse o dos dedos en el trackpad: desliza las fichas."""
        if self.menu == "fichas" and not self.config and not self.pausa:
            self.desliza = max(0.0, min(self.tope, self.desliza - pasos * 26))

    def subir(self, pos) -> None:
        self.raton = pos
        self.presionado, self.apretado, self.barra = False, "", False
        if self.config or self.config_recien:
            # El clic que cerró las configuraciones no debe elegir nada más al soltarse.
            self.config_recien = False
            if self.config:
                self.config.soltar()
            return
        if self.arrastre:
            self._soltar_arrastre(pos)
            return
        if self.siguiente:
            return
        if self.pantalla in ("cooperativo", "sala"):
            self._clic_sala(pos)
        elif self.pantalla == "inicio" and BOTON_COOPERATIVO.collidepoint(pos):
            self.pantalla = "cooperativo"
        elif self.pantalla == "inicio" and BOTON_CONFIGURAR.collidepoint(pos):
            self.configurar()
        elif self.pantalla == "inicio":
            for i in range(len(B.DIFICULTADES)):
                if tarjeta(i).collidepoint(pos):
                    self.elegido = i
                    self._continuar()
        elif self.pantalla in ("resumen", "derrota") and BOTON.collidepoint(pos):
            self._continuar()

    def tecla(self, k: int) -> None:
        if self.config:
            self._ajustado(self.config.tecla(k))
            self.config_recien = False
            return
        self.teclas.add(k)
        if self.pausa:
            if k == pygame.K_c and not self._es_invitado:
                self.configurar()
                return
            self.pausa = False
            if k == pygame.K_x:
                self.abandonar(pantalla="inicio")
        elif self.siguiente:
            return
        elif self.pantalla in ("cooperativo", "sala"):
            self._tecla_sala(k)
        elif self.cine:
            if k in USAR:
                self._saltar_cine()
        elif self.menu:
            self._tecla_menu(k)
        elif self.pantalla == "jornada":
            # Espacio dispara donde se puede disparar; en las zonas seguras o con un lente, usa.
            if k == pygame.K_SPACE and (self.mundo.puede_disparar() or not self.mundo.opcion()):
                self._gatillo()
            elif k in USAR:
                self._usar()
            elif k == pygame.K_p:
                self.pausa = True
            elif k == pygame.K_TAB:
                self._abrir("fichas")
            elif k == pygame.K_m:
                self._abrir("mapa")
            elif k == pygame.K_r:
                self.orden("usar_item")
            elif k == pygame.K_g:
                self.orden("dar_item")
            elif pygame.K_1 <= k <= pygame.K_8:
                self.orden("elegir", k - pygame.K_1)
            elif k == pygame.K_t and self.red:
                if self.partida.fase != "jornada":
                    return
                if self.partida.puede_terminar():
                    self.orden("listo", "jornada")
                else:
                    self.vista.avisar_pendiente()
            elif self.depurar and not self._es_invitado:
                self._tecla_depuracion(k)
        elif self.pantalla == "inicio" and k == pygame.K_c:
            self.pantalla = "cooperativo"
        elif self.pantalla == "inicio" and k == pygame.K_o:
            self.configurar()
        elif self.pantalla == "inicio" and k in (*TECLAS[-1, 0], *TECLAS[1, 0]):
            self.elegido = max(0, min(len(B.DIFICULTADES) - 1, self.elegido + (1 if k in TECLAS[1, 0] else -1)))
        elif k in USAR:
            self._continuar()

    # --- Menús ---

    def _abrir(self, menu: str) -> None:
        if self.fin is None and self.partida.fase == "jornada":
            self.menu, self.pagina, self.desliza, self.tope, self.barra = menu, 0, 0.0, 0.0, False
            self.teclas.clear()
            self.presionado, self.apretado = False, ""

    def _casilla_en(self, pos) -> int | None:
        inv = self.partida.inventario
        return next((i for i in range(len(inv.pilas())) if casilla(i, inv.espacios).collidepoint(pos)), None)

    def _cerrar_menu(self) -> None:
        """Las fichas abiertas desde la mesa vuelven a la mesa."""
        self.menu = "mesa" if self.menu == "fichas" and self.desde_mesa else ""
        self.desde_mesa, self.arrastre = False, None

    def _ver_recetario(self) -> None:
        self._abrir("fichas")
        self.pagina, self.desde_mesa, self.arrastre = menus.PAGINA_RECETAS, True, None

    def _pasar_a_pagina(self, i: int) -> None:
        self.pagina, self.desliza, self.tope = i % len(menus.PAGINAS), 0.0, 0.0

    # --- Configuraciones ---

    def configurar(self) -> None:
        if self._es_invitado:
            return
        jugando = next((i for i, d in enumerate(B.DIFICULTADES) if self.partida and d.nombre == self.partida.dificultad.nombre), None)
        self.config = VistaAjustes(self.ajustes, self.elegido if jugando is None else jugando, jugando)
        self.teclas.clear()

    def _ajustado(self, que: str) -> None:
        """Aplica al instante el parámetro que cambió. «cerrar» guarda todo en parametros.py."""
        if que == "cerrar":
            self.config.mensaje = self.ajustes.guardar()
            if self.config.mensaje and not self.config.avisado:
                # Se queda abierta para que se lea; la segunda vez sí se cierra.
                self.config.avisado = True
                return
            self.config, self.config_recien = None, True
        elif que and self.partida and self.config.dificultad == self.config.jugando:
            self.partida.ajustar(B.DIFICULTADES[self.config.jugando])
            if self.mundo:
                self.mundo.ajustar()
                if que in CANTIDAD and self.partida.fase == "jornada":
                    self.mundo.ajustar_cantidad()

    def _tecla_menu(self, k: int) -> None:
        inv, mesa = self.partida.inventario, self.partida.mesa
        if k in (pygame.K_ESCAPE, pygame.K_p):
            self._cerrar_menu()
        elif self.menu == "mapa":
            lista = vista_mapa.orden(self.partida)
            if k in (pygame.K_m, *USAR):
                self._cerrar_menu()
            elif k == pygame.K_TAB:
                self._abrir("fichas")
            elif k in (*TECLAS[0, 1], *TECLAS[0, -1]):
                puestos = [p.puesto for p in lista]
                i = puestos.index(self.seguido) if self.seguido in puestos else -1 if k in TECLAS[0, 1] else 0
                self.seguido = puestos[(i + (1 if k in TECLAS[0, 1] else -1)) % len(puestos)]
        elif self.menu == "fichas":
            if k in (pygame.K_TAB, *TECLAS[1, 0], *TECLAS[-1, 0]):
                self._pasar_a_pagina(self.pagina + (-1 if k in TECLAS[-1, 0] else 1))
            elif k in (*TECLAS[0, 1], *TECLAS[0, -1]):
                self.rueda(-1.5 if k in TECLAS[0, 1] else 1.5)
            elif k in (pygame.K_PAGEDOWN, pygame.K_PAGEUP, *USAR):
                self.rueda(8 if k == pygame.K_PAGEUP else -8)
            elif k == pygame.K_m and not self.desde_mesa:
                self._abrir("mapa")
        elif k == pygame.K_TAB:
            self._ver_recetario()
        elif pygame.K_1 <= k <= pygame.K_8:
            i = k - pygame.K_1
            if i < len(inv.pilas()):
                self.orden("mover", "inventario", i, inv.pilas()[i][0], "mezcla")
        elif k == pygame.K_g:
            self.orden("guardar")
        elif k == pygame.K_q:
            self.orden("vaciar")
        elif k in USAR:
            if mesa.listo:
                self._recoger_de_mesa()
            else:
                self._mezclar()

    def _mezclar(self) -> None:
        mesa = self.partida.mesa
        if mesa.encargo:
            return
        if len(mesa.mezcla) < MEZCLA_MINIMA:
            self.dicho = "Pon de tres a cinco químicos en la mezcla. Puedes repetir alguno."
        else:
            # Si resulta, se cierra el menú para ver a Boris prepararlo.
            if self.orden("mezclar"):
                self._cerrar_menu()
            elif receta_de(mesa.mezcla) == "solucion":
                self.dicho = "Por hoy se acabó la base para la solución. Mañana llega más."
            else:
                self.dicho = menus.FALLO

    def _recoger_de_mesa(self) -> None:
        o = self.mundo.opcion()
        if o is None or o.accion != "recoger":
            return
        if not self.partida.inventario.cabe(self.partida.mesa.encargo):
            self.dicho = "No te cabe. Guarda algo en el estante."
            return
        self.dicho = "¡Te quedó perfecto! Llévaselo a quien lo necesite." if self.partida.mesa.encargo != "solucion" else "¡Lista! Úsala con R para llenar tu botella."
        self.orden("usar", *pedido(o))

    def _clic_menu(self, pos) -> None:
        if self.menu == "mapa":
            q = vista_mapa.persona_en(pos, self.partida, self.mapa)
            if vista_mapa.CERRAR.collidepoint(pos):
                self._cerrar_menu()
            else:
                self.seguido = None if q is None or q.puesto == self.seguido else q.puesto
        elif self.menu == "fichas":
            if self.tope and menus.RIEL.inflate(8, 0).collidepoint(pos):
                self.barra = True
                self.mover(pos)
            if menus.CERRAR.collidepoint(pos):
                self._cerrar_menu()
            for i, r in enumerate(menus.PESTANAS):
                if r.collidepoint(pos):
                    self._pasar_a_pagina(i)
        elif menus.CERRAR.collidepoint(pos):
            self._cerrar_menu()
        elif menus.BOTON_RECETARIO.collidepoint(pos):
            self._ver_recetario()
        elif menus.BOTON_MEZCLAR.collidepoint(pos):
            self._mezclar()
        elif menus.BOTON_GUARDAR.collidepoint(pos):
            self.orden("guardar")
        elif menus.CASILLA_LISTO.collidepoint(pos):
            self._recoger_de_mesa()
        else:
            self.arrastre, self.agarre = menus.origen_en(pos, self.partida), pos

    def _soltar_arrastre(self, pos) -> None:
        """Arrastrar lleva a la zona donde se suelta. Un clic manda a la mezcla o, desde ella, al inventario."""
        (origen, cual, clave), self.arrastre = self.arrastre, None
        movido = math.dist(pos, self.agarre) > 8
        if origen == "mundo":
            inv = self.partida.inventario
            if movido and self._casilla_en(pos) is None:
                self.orden("dar_item")
            elif not movido and cual:
                self.orden("usar_item")
            inv.elegido = max(0, min(inv.elegido, len(inv.pilas()) - 1))
            return
        if movido:
            destino = next((z for z, r in menus.ZONAS.items() if r.collidepoint(pos)), origen)
        else:
            destino = "inventario" if origen == "mezcla" else "mezcla"
        if destino != origen and not self.orden("mover", origen, cual, clave, destino):
            self.dicho = "Los medicamentos se quedan contigo." if clave not in QUIMICOS else "Ahí ya no cabe nada más."

    def soltar_tecla(self, k: int) -> None:
        self.teclas.discard(k)
        if self.config:
            self.config.soltar()

    def perder_foco(self) -> None:
        self.teclas.clear()
        self.arrastre = None
        self.presionado, self.apretado, self.barra = False, "", False
        if self.config:
            self.config.soltar()
        # En cooperativo el juego no se detiene por uno.
        if self.pantalla == "jornada" and self.partida.fase == "jornada" and not self.red:
            self.pausa = True

    def _tecla_depuracion(self, k: int) -> None:
        """F1 y F2 bajan y suben 20 el primer estuche; F3 salta al día siguiente; F4 enferma a alguien con sus lentes puestos y luego lo empeora."""
        p = self.partida.personas[0]
        if k in (pygame.K_F1, pygame.K_F2):
            p.contaminacion = min(99.0, limitar(p.contaminacion + (20 if k == pygame.K_F2 else -20)))
        elif k == pygame.K_F4:
            todos = self.partida.personas
            enfermo, usa = next((q for q in todos if q.enfermedad), None), next((q for q in todos if all(h.lente for h in q.ojos.values())), None)
            if enfermo:
                enfermo.enfermedad.nivel = min(len(NIVELES), enfermo.enfermedad.nivel + 1)
            elif usa:
                self.partida.enfermar(usa, random.choice(list(ENFERMEDADES)), 2)
        elif k == pygame.K_F3:
            self.partida.fase = "resumen"
            self._ir(self._jornada)

    # --- Flujo ---

    def _ir(self, accion) -> None:
        self.siguiente, self.fundido = accion, FUNDIDO

    def _continuar(self) -> None:
        if self.red:
            if self.pantalla == "resumen":
                self.orden("listo", "resumen")
            elif self.pantalla == "derrota" and self.red.es_anfitrion:
                self._ir(self.ir_a_sala)
        elif self.pantalla == "derrota":
            self._ir(lambda: setattr(self, "pantalla", "inicio"))
        else:
            self._ir(self._jornada)

    def _jornada(self) -> None:
        if self.pantalla in ("inicio", "sala") or self.partida is None:
            semilla = self.semilla if self.semilla is not None else random.randrange(2**32)
            nombres = self.red.nombres() if self.red else [(0, "Gotita")]
            self.partida = Partida(semilla, B.DIFICULTADES[self.elegido], tuple(n for _, n in nombres))
            for j, (numero, _) in zip(self.partida.jugadores, nombres):
                j.numero, j.remoto = numero, numero != 0
            self.partida.por_votos = self.red is not None
        self.partida.empezar_dia()
        self.mundo = Mundo(self.partida, self.mapa)
        self.mostrar_jornada()

    def mostrar_jornada(self) -> None:
        """Muestra el mundo actual desde cero."""
        self.efectos = Efectos()
        self.vista.centrar(self.mundo)
        self.pantalla, self.fin, self.cine, self.sueno, self.menu = "jornada", None, None, 0.0, ""
        self.desde_mesa, self.arrastre, self.seguido = False, None, None
        self.siguiente, self.fundido = None, FUNDIDO

    def _usar(self) -> None:
        o = self.mundo.opcion()
        # Revivir pide mantener la tecla: lo lleva el mundo.
        if o is None or self.fin is not None or o.accion == "revivir":
            return
        if o.hueco and o.hueco.tipo == "ojo" and self._vale_cine(o):
            self.cine, self.t_cine = o, 0.0
            self.lente_cine = o.hueco.lente if o.accion == "tomar" else self.partida.mano
            self.teclas.clear()
            self.presionado, self.apretado = False, ""
        else:
            self.orden("usar", *pedido(o))
            if o.accion == "mesa":
                self.dicho = self.mundo.consejo() or menus.SALUDO
                self._abrir("mesa")

    def _vale_cine(self, o: Opcion) -> bool:
        """Un lente que no corresponde se rechaza en el acto, sin escena."""
        mano = self.partida.mano
        return o.accion == "tomar" or (o.hueco.lente is None and mano.ojo == o.hueco.ojo and mano.receta == o.hueco.receta)

    def _saltar_cine(self) -> None:
        # El acercamiento inicial siempre se ve: evita saltarla con la misma pulsación.
        if self.t_cine > CINE * ACERCA:
            self.t_cine = CINE

    def actualizar(self, dt: float) -> None:
        dt = min(dt, B.MAX_POR_CUADRO)
        self.cuadro += (dt - self.cuadro) * 0.05
        if self.red:
            self.red.recibir(self)
            if self._es_invitado and self.red.adios:
                self.abandonar(self.red.adios)
        if self.config:
            self._ajustado(self.config.avanzar(dt))
            if not self.red:
                self.tiempo += dt
                return
        if self.pausa and not self.red:
            return
        self.tiempo += dt
        if self.menu in ("fichas", "mapa") and not self.red:
            return
        if self.fundido > 0:
            self.fundido -= dt
            if self.fundido <= 0 and self.siguiente:
                accion, self.siguiente, self.fundido = self.siguiente, None, FUNDIDO
                accion()
        self.efectos.actualizar(dt)
        en_cine = self.cine is not None
        if en_cine:
            self.t_cine += dt
            if self.t_cine >= CINE:
                o, self.cine = self.cine, None
                self.orden("usar", *pedido(o))
                self._eventos()
        if self.pantalla == "jornada" and self.mundo and (self.red or not en_cine):
            self._actualizar_jornada(dt)
        elif self.red and self.red.es_anfitrion and self.pantalla == "resumen" and not self.siguiente and self.partida.todos_listos():
            self._ir(self._jornada)
        if self.red:
            self.red.enviar(self, dt)

    def _actualizar_jornada(self, dt: float) -> None:
        m, p, yo = self.mundo, self.partida, self.partida.activo
        if self.red and not (yo.en_pie and p.fase == "jornada"):
            # El mundo no esperó: se cierra lo que estuviera mirando.
            self.cine, self.menu, self.arrastre = None, "", None
        dx = sum(d[0] for d, ks in TECLAS.items() if self.teclas & set(ks))
        dy = sum(d[1] for d, ks in TECLAS.items() if self.teclas & set(ks))
        libre = not self.cine and not self.menu and not self.config
        yo.direccion, yo.correr = (dx, dy) if libre else (0.0, 0.0), libre and bool(self.teclas & CORRER)
        yo.limpia = libre and (pygame.K_q in self.teclas or self.apretado == "limpiar")
        yo.ayuda = libre and (bool(self.teclas & set(USAR)) or self.apretado == "usar")
        yo.apunta = math.atan2(self.raton[1] + self.vista.y - m.y, self.raton[0] + self.vista.x - m.x)
        yo.dispara = libre and (self.presionado or pygame.K_SPACE in self.teclas)
        if self.clic and libre:
            # Cada clic vale un disparo, aunque se suelte enseguida o llegue durante la recarga.
            yo.gatillo = yo.recarga + B.GATILLO
        self.clic = False
        if self._es_invitado:
            self.red.avanzar(m, dt)
        else:
            m.avanzar(dt)
        for j in p.jugadores:
            if j.corriendo:
                self.efectos.salpicar(j.x - j.vx * 0.05, j.y + 6, objetos.COLOR_JUGADOR[j.numero], 1, 30)
            if j.limpiando:
                self.efectos.salpicar(j.x + self.efectos.azar.uniform(-12, 12), j.y - 20, P.CRISTAL[1:4], 2, 60)
        if not self.red:
            # Dormir pide mantener el botón: no se termina el día sin querer.
            if pygame.K_t in self.teclas and p.fase == "jornada" and not p.puede_terminar():
                self.vista.avisar_pendiente()
            durmiendo = p.fase == "jornada" and p.puede_terminar() and (pygame.K_t in self.teclas or self.apretado == "dormir")
            self.sueno = self.sueno + dt / B.DORMIR_ESPERA if durmiendo else 0.0
            if self.sueno >= 1:
                p.dormir()
                self.sueno, self.apretado = 0.0, ""
                self.teclas.discard(pygame.K_t)
        self._eventos()
        self.vista.actualizar(m, dt)
        if self.fin is None and not self.siguiente:
            if p.fase == "resumen":
                self.fin = 0.2
            elif p.fase == "derrota":
                self.fin = 1.3
        elif self.fin is not None:
            self.fin -= dt
            if self.fin <= 0:
                self.fin = None
                self._ir(lambda: setattr(self, "pantalla", p.fase))

    def _eventos(self) -> None:
        eventos = self.mundo.sacar_eventos()
        if self._es_invitado:
            # Lo que hacen las balas de esta copia se ve al instante, sin esperar al anfitrión.
            yo = self.partida.activo.numero
            propios = [e for e in eventos if e.tipo == "chispa" or e.tipo == "disparo" and e.quien == yo]
            eventos, self.eventos_de_red = self.eventos_de_red, []
            # Los disparos ajenos vuelan por su cuenta en esta copia; los propios ya salieron.
            for e in eventos:
                if e.tipo == "disparo" and e.quien != self.partida.activo.numero:
                    self.mundo.lanzar(self.partida.jugador(e.quien) or self.partida.activo, e.x, e.y, float(e.texto))
            self.mundo.eventos.clear()
            eventos = [e for e in eventos if e.tipo != "disparo" or e.quien != yo] + propios
        elif self.red:
            self.red.anotar([e for e in eventos if e.tipo != "chispa"])
        for e in eventos:
            self._reaccionar(e)

    def _reaccionar(self, e: Evento) -> None:
        f, mio = self.efectos, e.quien == self.partida.activo.numero
        if e.tipo == "toque":
            f.salpicar(e.x, e.y, P.VERDE[3:], 18, 150)
            f.flotar(e.texto, e.x, e.y - 40, P.OLIVA if e.texto.startswith("Lente") else P.ROJO)
            f.sacudida = 0.18 if mio else f.sacudida
        elif e.tipo == "rechazo":
            f.flotar(e.texto, e.x, e.y - 40, P.ROJO)
            f.sacudida = 0.1 if mio else f.sacudida
        elif e.tipo in ("caida", "revivida", "noticia"):
            if not (mio and e.tipo == "caida"):
                self.vista.contar(e.texto)
            if e.tipo == "caida":
                f.salpicar(e.x, e.y, objetos.COLOR_JUGADOR[e.quien], 40, 170)
                f.sacudida = 0.4 if mio else 0.15
            elif e.tipo == "revivida":
                f.salpicar(e.x, e.y, P.JADE[1:], 50, 190)
        elif e.tipo == "recogido":
            f.salpicar(e.x, e.y, P.CRISTAL[2:], 16, 120)
            f.flotar(e.texto, e.x, e.y - 24, P.AZUL)
        elif e.tipo == "sanado":
            f.salpicar(e.x, e.y, P.ROSA[1:], 30, 150)
            f.flotar(e.texto, e.x, e.y - 24, P.ROJO)
        elif e.tipo == "disparo":
            self.disparos += mio
            a = float(e.texto)
            f.salpicar(e.x + math.cos(a) * 13, e.y + math.sin(a) * 13, objetos.COLOR_JUGADOR[e.quien][1:], 4, 70)
        elif e.tipo == "chispa":
            f.salpicar(e.x, e.y, P.CRISTAL[2:], 6, 80)
        elif e.tipo == "impacto":
            f.salpicar(e.x, e.y, P.CRISTAL[2:], 5, 90)
        elif e.tipo == "rebote":
            f.salpicar(e.x, e.y, P.ACERO[2:], 9, 150)
        elif e.tipo == "muerto":
            jefe = e.texto in B.JEFES
            f.salpicar(e.x, e.y, P.VERDE[2:], 60 if jefe else 22, 200 if jefe else 140)
            if jefe:
                self.vista.contar(f"¡{B.JEFES[e.texto].nombre} derrotado!")
                f.sacudida = 0.4
        elif e.tipo == "jefe":
            self.vista.aviso_jefe, self.vista.reloj_jefe = e.texto, 5.0
            f.sacudida = 0.4
        elif e.tipo == "aviso" and not mio:
            return
        elif e.tipo == "aviso":
            f.flotar(e.texto, e.x, e.y - 40, P.NARANJA)
        elif e.tipo == "curado":
            f.salpicar(e.x, e.y - 40, P.JADE[1:], 50, 190)
            f.flotar(e.texto, e.x, e.y - 50, P.AZUL)
        elif e.tipo == "quiste":
            f.flotar(e.texto, e.x, e.y - 40, P.AZUL)
        elif e.tipo == "tomado":
            f.salpicar(e.x, e.y, P.CRISTAL[3:], 14, 110)
        elif e.tipo == "dejado":
            f.salpicar(e.x, e.y - 30, P.CELESTE[1:], 24, 140)
        elif e.tipo == "atendida":
            f.flotar(e.texto, e.x, e.y - 62, P.AZUL)
        elif e.tipo == "derrota":
            f.sacudida = 1.0
        elif e.tipo == "estallido":
            f.salpicar(e.x, e.y, {"pus": P.DORADO[1:], "aguja": P.ACERO[2:], "onda": P.ROSA[1:]}.get(e.texto, P.VERDE[3:]), 20 if e.texto == "onda" else 2, 80)
            if e.texto == "onda" and math.hypot(e.x - self.mundo.x, e.y - self.mundo.y) < 350:
                f.sacudida = 0.2

    # --- Dibujo ---

    def dibujar(self, s: pygame.Surface) -> None:
        if self.config:
            self.config.dibujar(s, self.raton)
            return
        if self.cine:
            self._dibujar_cine(s)
        elif self.menu == "fichas":
            self.tope = menus.fichas(s, self.partida, self.tiempo, self.pagina, self.desde_mesa, self.desliza)
            self.desliza = min(self.desliza, self.tope)
        elif self.menu == "mapa":
            vista_mapa.dibujar(s, self.mundo, self.raton, next((p for p in self.partida.personas if p.puesto == self.seguido), None), self.tiempo)
        elif self.menu == "mesa":
            menus.mesa(s, self.partida, self.tiempo, self.raton, self.dicho, self.arrastre)
        elif self.pantalla == "jornada":
            self.vista.dibujar(s, self.mundo, self.efectos, self.tiempo, None if self.fin else self.mundo.opcion(), sueno=self.sueno, seguido=self.seguido)
            if self._es_invitado and self.red.ping is not None:
                lenta = self.red.ping > 150
                escribir(s, f"Red{' lenta' if lenta else ''}: {self.red.ping} ms · {1 / max(0.001, self.cuadro):.0f} fps", W - 7, 100, P.ROJO if lenta else P.TINTA[1], 1, P.BLANCO, "derecha")
            if self.apuntando:
                objetos.mira(s, *self.raton, self.partida.activo.recarga <= 0)
            if self.arrastre and math.dist(self.raton, self.agarre) > 8:
                objetos.item(s, self.arrastre[2], *self.raton)
            if self.depurar:
                self._depuracion(s)
        else:
            {"inicio": self._inicio, "resumen": self._resumen, "derrota": self._derrota,
             "cooperativo": lambda s: salas.cooperativo(s, self), "sala": lambda s: salas.sala(s, self, salas.tarjeta_sala)}[self.pantalla](s)
        if self.pausa:
            s.fill((90, 90, 90), special_flags=pygame.BLEND_RGB_ADD)
            escribir(s, "El juego sigue" if self.red else "Pausa", CX, 122, P.AZUL, 5, P.BLANCO)
            self._boton(s, "Seguir jugando", BOTON_SEGUIR, 1)
            if not self._es_invitado:
                self._boton(s, "(C) Configuraciones", BOTON_AJUSTES, 1)
            self._boton(s, "(X) Ir al menú", BOTON_MENU, 1)
            nota = "Se pierde la partida actual"
            if self.red:
                nota = "Sales de la partida; los demás siguen" if self._es_invitado else "Si sales, la partida termina para todos"
            escribir(s, nota, CX, 250, P.TINTA[0], 1, P.BLANCO)
        if self.fundido > 0:
            t = self.fundido / FUNDIDO
            self._velo(s, 1 - t if self.siguiente else t)

    @staticmethod
    def _velo(s, fuerza: float) -> None:
        velo = pygame.Surface(B.LIENZO)
        velo.fill(P.BLANCO)
        velo.set_alpha(round(255 * max(0.0, min(1.0, fuerza))))
        s.blit(velo, (0, 0))

    def _dibujar_cine(self, s) -> None:
        t, o = self.t_cine / CINE, self.cine
        if t < ACERCA:
            # Acercamiento al espejo.
            self.vista.dibujar(s, self.mundo, self.efectos, self.tiempo, None, interfaz=False)
            k = t / ACERCA
            zoom = 1 + 4 * k ** 1.8
            ancho, alto = W / zoom, H / zoom
            x, y = o.x - self.vista.x, o.y - 80 - self.vista.y
            r = pygame.Rect(0, 0, max(8, round(ancho)), max(5, round(alto)))
            r.center = (round(CX + (x - CX) * min(1, k * 2)), round(H / 2 + (y - H / 2) * min(1, k * 2)))
            r.clamp_ip(s.get_rect())
            s.blit(pygame.transform.scale(s.subsurface(r).copy(), B.LIENZO), (0, 0))
            self._velo(s, (k - 0.6) * 2.5)
            return
        if t < RETRATO:
            k = (t - ACERCA) / (RETRATO - ACERCA)
            ojo_gigante.retrato(s, max(0.0, k - 0.35) / 0.65, o.persona.cara, o.hueco.lado, o.persona.enfermedad)
            self._velo(s, max(1 - k * 6, (k - 0.85) * 6))
            return
        k = (t - RETRATO) / (1 - RETRATO)
        sacar = o.accion == "tomar"
        lente = self.lente_cine
        ojo_gigante.dibujar(
            s, k if sacar else 1 - k, o.persona.cara, o.hueco.lado, lente.contaminacion / B.LENTE_LIMITE, self.tiempo, o.persona.enfermedad
        )
        escribir(s, f"{o.persona.nombre} · ojo {o.hueco.lado}", 12, H - 14, P.TINTA[0], 2, P.BLANCO, "izquierda")
        escribir(s, "(E) saltar", W - 10, H - 12, P.TINTA[1], 1, P.BLANCO, "derecha")
        self._velo(s, max(1 - k * 8, (k - 0.93) * 14))

    def _depuracion(self, s) -> None:
        rosa, cam = (255, 0, 200), (self.vista.x, self.vista.y)
        m = self.mundo
        pygame.draw.circle(s, rosa, (m.x - cam[0], m.y - cam[1]), B.JUGADOR_RADIO, 1)
        for e in m.enemigos:
            for x, y in [(e.x, e.y), *([] if e.tipo in B.JEFES else e.cuerpo)]:
                pygame.draw.circle(s, rosa, (x - cam[0], y - cam[1]), B.DEFS[e.tipo].radio, 1)
        escribir(s, f"Semilla {self.partida.semilla} · F1 y F2: contaminación · F3: otro día · F4: enfermar", CX, 52, rosa, 1, P.BLANCO)
        escribir(s, f"Clics, toques y espacios recibidos: {self.pedidos_disparo} · Disparos: {self.disparos}", CX, 64, rosa, 1, P.BLANCO)

    def _fondo(self, s) -> None:
        """El ojo gigante muy aclarado, detrás de los textos."""
        x = CX + round(16 * math.sin(self.tiempo * 0.7))
        ojo_gigante.ojo_abierto(s, 4, False, x, ojo_gigante.CY + round(5 * math.sin(self.tiempo * 1.1)), 34)
        self._velo(s, 0.62)

    def _titulo(self, s, texto, y, escala, color=P.AZUL) -> None:
        escribir(s, texto, CX, y + 2, P.CELESTE[1], escala, P.BLANCO)
        escribir(s, texto, CX, y, color, escala)
        linea = y + escala * 6 + 6
        for lado in (-1, 1):
            pygame.draw.line(s, color, (CX + lado * 8, linea), (CX + lado * 150, linea))
        pygame.draw.polygon(s, color, [(CX, linea - 4), (CX + 4, linea), (CX, linea + 4), (CX - 4, linea)])

    def _boton(self, s, texto, r=BOTON, escala=2) -> None:
        encima = r.collidepoint(self.raton)
        pygame.draw.rect(s, P.NEGRO, r.inflate(4, 4))
        pygame.draw.rect(s, P.CELESTE[1 if encima else 2], r)
        pygame.draw.rect(s, P.BLANCO, r, 1)
        escribir(s, texto, *r.center, P.TINTA[0], escala, P.BLANCO)

    @staticmethod
    def _parrafo(s, texto, y, color, escala=2, ancho=560) -> None:
        for i, linea in enumerate(partir(texto, ancho, escala)):
            escribir(s, linea, CX, y + i * 11 * escala, color, escala, P.BLANCO)

    def _inicio(self, s) -> None:
        self._fondo(s)
        self._titulo(s, "Contacto", 46, 7)
        self._boton(s, "(C) Cooperativo", BOTON_COOPERATIVO, 1)
        self._boton(s, "(O) Configuraciones", BOTON_CONFIGURAR, 1)
        self._parrafo(s, "Lleva los lentes de cada paciente entre sus ojos y su estuche sin que los microbios los ensucien.", 112, P.TINTA[0], 2, 600)
        for i, (texto, color) in enumerate((
            ("Van cruzados: ojo derecho al lado I, ojo izquierdo al lado D.", P.AZUL),
            ("WASD o flechas: moverse  ·  E: tomar y dejar lentes  ·  Mouse: apuntar  ·  Clic o espacio: disparar (sin lente)", P.TINTA[0]),
            ("Tab: tareas del día, pacientes, enfermedades y recetas  ·  M: mapa con cada paciente y su estuche  ·  Shift: correr", P.TINTA[0]),
            ("Un lente sucio puede infectar el ojo al otro día. Para curarlo, caza los microbios que sueltan sus químicos", P.TINTA[0]),
            ("En un lavamanos, mantén Q para limpiar  ·  R: usar  ·  G: soltar  ·  Con tres mucinas se hace una vida", P.TINTA[0]),
            ("En la vida real, cada lente va en el lado de su propio ojo. Sigue las indicaciones de tu especialista.", P.TINTA[1]),
        )):
            escribir(s, texto, CX, 164 + i * 14, color, 1, P.BLANCO)
        escribir(s, "Elige la dificultad", CX, 249, P.AZUL, 1, P.BLANCO)
        for i, d in enumerate(B.DIFICULTADES):
            r = tarjeta(i)
            if r.collidepoint(self.raton) and self.raton != self._raton_previo:
                self.elegido = i
            elegida = i == self.elegido
            pygame.draw.rect(s, P.NEGRO, r.inflate(4, 4))
            pygame.draw.rect(s, P.CELESTE[1 if elegida else 3], r)
            pygame.draw.rect(s, P.BLANCO, r, 2 if elegida else 1)
            escribir(s, f"· {d.nombre} ·" if elegida else d.nombre, r.centerx, r.y + 17, P.TINTA[0], 2, P.BLANCO)
            for j, linea in enumerate(partir(d.descripcion, r.w - 14, 1)):
                escribir(s, linea, r.centerx, r.y + 35 + j * 10, P.TINTA[0], 1, P.BLANCO)
            escribir(s, f"{d.disparos_para_matar} disparos/mob", r.x + 10, r.y + 66, P.TINTA[0], 1, P.BLANCO, "izquierda")
            escribir(s, f"{d.ml_por_tarea:g} ml/paciente", r.right - 10, r.y + 66, P.AZUL, 1, P.BLANCO, "derecha")
        self._raton_previo = self.raton

    def _resumen(self, s) -> None:
        self._fondo(s)
        r = self.partida.resumen
        self._titulo(s, f"Día {r.dia} superado", 44, 4)
        toques = "¡Ningún toque!" if r.toques == 0 else f"Toques: {r.toques}"
        escribir(s, f"{toques}  ·  +{r.puntos} puntos", CX, 92, P.AZUL, 2, P.BLANCO)
        personas = self.partida.personas
        mitad = (len(personas) + 1) // 2
        for c in range(2 if mitad else 0):
            escribir(s, "Contaminación del estuche", 50 + c * 290, 114, P.TINTA[1], 1, P.BLANCO, "izquierda")
        for i, p in enumerate(personas):
            x, y = 50 + i // mitad * 290, 130 + i % mitad * 18
            escribir(s, p.nombre, x, y, P.TINTA[0], 1, P.BLANCO, "izquierda")
            escribir(s, f"{mostrar(p.contaminacion)}/100", x + 105, y, P.ESTADO[estado_de(p.contaminacion)], 1, P.BLANCO)
            escribir(s, "Lentes guardados" if p.estado == "guardado" else "Usa sus lentes", x + 250, y, P.TINTA[1], 1, P.BLANCO, "derecha")
        escribir(s, f"Vida: {math.ceil(self.partida.vida)}/{B.VIDA_MAX}  ·  Solución: {mostrar(r.frasco)}/{self.partida.dificultad.capacidad_solucion:g} ml", CX, 286, P.TINTA[0], 1, P.BLANCO)
        j = self.partida.jugadores
        if self.partida.fuera():
            nombres = " y ".join(q.nombre for q in self.partida.fuera())
            escribir(s, f"Fuera: {nombres}. Usa una vida en el cofre del laboratorio", CX, 297, P.ROJO, 1, P.BLANCO)
        self._boton(s, f"{'Esperando' if self.partida.activo.listo else 'Seguir'} {sum(q.listo for q in j)}/{len(j)}" if self.red else "Otro día")

    def _derrota(self, s) -> None:
        self._fondo(s)
        p = self.partida
        self._titulo(s, p.titulo_derrota, 80, 4, P.ROJO)
        self._parrafo(s, p.causa_derrota, 150, P.TINTA[0])
        escribir(s, f"{p.dificultad.nombre}: {'llegaron' if p.cooperativo else 'llegaste'} al día {p.dia} con {p.puntos} puntos", CX, 250, P.AZUL, 2, P.BLANCO)
        if self._es_invitado:
            escribir(s, "Esperando a que el anfitrión vuelva a la sala", CX, 320, P.TINTA[0], 1, P.BLANCO)
        else:
            self._boton(s, "Volver a la sala" if self.red else "Reintentar", escala=1 if self.red else 2)
