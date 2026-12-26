"""Quien crea la partida: su computador lleva el juego y cuenta a los invitados lo que pasa."""

import json
import math
import socket
import time

from .. import balance as B
from ..nucleo.ordenes import ejecutar
from .canal import PUERTO, VERSION, Canal
from .codigo import codificar, foto

# Actualizaciones por segundo.
FOTOS = 30
# Fotos en camino como máximo: si la red se atasca se saltan algunas, en vez de llegar todas tarde.
EN_CAMINO = 8
# Distancia hasta la que un invitado necesita ver a los microbios.
CERCA = 620
# Ningún número que envíe un invitado puede ser mayor.
TOPE = 1e6
# Conexiones que aún no se presentan, y cuánto se las espera.
NUEVOS_MAX, NUEVOS_ESPERA = 8, 5.0


def limpiar_nombre(texto) -> str:
    """Hasta 10 letras, números o espacios."""
    nombre = "".join(c for c in str(texto) if c.isalnum() or c in " -").strip()[:10].strip()
    return nombre or "Gotita"


def _texto(v) -> str:
    return json.dumps(v, separators=(",", ":"))


class Invitacion:
    """Un invitado conectado."""

    def __init__(self, numero: int, nombre: str, canal: Canal) -> None:
        self.numero, self.nombre, self.canal = numero, nombre, canal
        # Última entrada y última orden recibidas: el invitado las usa para corregirse.
        self.entrada = self.orden = 0
        self.eventos: list = []
        self.sabe_partida = None
        # Fotos enviadas y recibidas por el invitado, y lo último que se le contó de cada sección.
        self.enviadas = self.vistas = 0
        self.contado: dict[str, str] = {}


class Anfitrion:
    es_anfitrion = True

    def __init__(self, nombre: str, puerto: int = PUERTO) -> None:
        self.nombre = limpiar_nombre(nombre)
        self.numero = 0
        self.puerta = socket.create_server(("0.0.0.0", puerto), backlog=8)
        self.puerta.setblocking(False)
        self.puerto = self.puerta.getsockname()[1]
        self.invitados: list[Invitacion] = []
        self._nuevos: list[Canal] = []
        self._reloj = 0.0
        self._reloj_sala = 0.0
        # Hora de las fotos.
        self.hora = 0.0
        # Texto para mostrar en la sala.
        self.aviso = ""

    def nombres(self) -> list[tuple[int, str]]:
        return [(0, self.nombre)] + [(i.numero, i.nombre) for i in self.invitados]

    def cerrar(self) -> None:
        for i in self.invitados:
            i.canal.enviar(["adios", "La partida terminó: se fue quien la creó."])
            i.canal.cerrar()
        for c in self._nuevos:
            c.cerrar()
        self.puerta.close()

    # --- Recibir ---

    def recibir(self, app) -> None:
        self._aceptar()
        for canal in self._nuevos[:]:
            mensajes = canal.recibir()
            if mensajes:
                self._nuevos.remove(canal)
                self._presentar(app, canal, mensajes[0])
            elif canal.cerrado or time.monotonic() - canal.ultimo > NUEVOS_ESPERA:
                canal.cerrar()
                self._nuevos.remove(canal)
        for i in self.invitados[:]:
            for mensaje in i.canal.recibir():
                if not self._atender(app, i, mensaje):
                    i.canal.cerrar()
                    break
            if i.canal.cerrado:
                self._despedir(app, i)

    def _aceptar(self) -> None:
        while True:
            try:
                sock, _ = self.puerta.accept()
            except (BlockingIOError, InterruptedError):
                return
            except OSError:
                return
            if len(self._nuevos) >= NUEVOS_MAX:
                sock.close()
            else:
                self._nuevos.append(Canal(sock, 20_000))

    def _presentar(self, app, canal: Canal, mensaje: list) -> None:
        causa = None
        if len(mensaje) != 3 or mensaje[0] != "hola" or mensaje[1] != VERSION:
            causa = "Tu juego y el de tu amigo son de versiones distintas."
        elif len(self.invitados) + 1 >= B.JUGADORES_MAX:
            causa = f"La partida está llena: son {B.JUGADORES_MAX} como máximo."
        if causa:
            canal.enviar(["adios", causa])
            canal.cerrar()
            return
        usados = {i.numero for i in self.invitados}
        numero = next(n for n in range(1, B.JUGADORES_MAX) if n not in usados)
        nombre = limpiar_nombre(mensaje[2])
        repetidos = {n for _, n in self.nombres()}
        if nombre in repetidos:
            nombre = next(n for k in range(2, 9) if (n := f"{nombre[:8]} {k}") not in repetidos)
        i = Invitacion(numero, nombre, canal)
        self.invitados.append(i)
        canal.enviar(["hola", numero, nombre])
        self._reloj_sala = 0.0
        self.aviso = f"{nombre} se unió"
        if app.partida and app.pantalla != "sala":
            j = app.partida.agregar_jugador(numero, nombre)
            j.remoto = True
            app.mundo.entrar(j)

    def _despedir(self, app, i: Invitacion) -> None:
        self.invitados.remove(i)
        self._reloj_sala = 0.0
        self.aviso = f"{i.nombre} se desconectó"
        j = app.partida.jugador(i.numero) if app.partida and app.pantalla != "sala" else None
        if j:
            app.mundo.salir(j)

    def _atender(self, app, i: Invitacion, mensaje: list) -> bool:
        """Falso si el mensaje no tiene sentido: ese invitado se desconecta."""
        tipo, *datos = mensaje
        if tipo == "sigo" and len(datos) == 1 and type(datos[0]) is int:
            i.vistas = min(i.enviadas, max(i.vistas, datos[0]))
            return True
        en_juego = app.partida is not None and app.pantalla != "sala"
        j = app.partida.jugador(i.numero) if en_juego else None
        if tipo == "entrada" and len(datos) == 6:
            enteros, sitio, botones, disparos = datos[:3], datos[3], datos[4], datos[5]
            if not all(type(n) is int for n in enteros) or not self._numeros(sitio, 6):
                return False
            if type(botones) is not list or len(botones) != 3 or not all(type(b) is bool for b in botones):
                return False
            if type(disparos) is not list or len(disparos) > 8 or not all(self._numeros(d, 3) for d in disparos):
                return False
            i.entrada, vistas, lugar = enteros
            i.vistas = min(i.enviadas, max(i.vistas, vistas))
            if j:
                x, y, vx, vy, dx, dy = sitio
                j.direccion = (max(-1.0, min(1.0, dx)), max(-1.0, min(1.0, dy)))
                j.correr, j.limpia, j.ayuda = botones
                # Si el juego la cambió de lugar y el invitado aún no se entera, lo que dice ya no vale.
                if lugar == j.lugar and j.en_pie:
                    j.vx, j.vy = max(-900.0, min(900.0, vx)), max(-900.0, min(900.0, vy))
                    app.mundo.ubicar_remoto(j, x, y)
                    for d in disparos:
                        app.mundo.disparo_remoto(j, *d)
            return True
        if tipo == "orden" and len(datos) == 3:
            n, nombre, args = datos
            if type(n) is not int or type(nombre) is not str or type(args) is not list:
                return False
            i.orden = n
            if j:
                ejecutar(app.mundo, j, nombre, args)
            return True
        return False

    @staticmethod
    def _numeros(v, n: int) -> bool:
        return type(v) is list and len(v) == n and all(type(d) in (int, float) and math.isfinite(d) and abs(d) < TOPE for d in v)

    # --- Enviar ---

    def ordenar(self, nombre: str, args: list) -> None:
        """El anfitrión ya la ejecutó en su propio mundo."""

    def anotar(self, eventos: list) -> None:
        """Los eventos no se pueden saltar: se guardan hasta la próxima actualización de cada invitado."""
        if eventos and self.invitados:
            nuevos = codificar(eventos)
            for i in self.invitados:
                i.eventos += nuevos

    def enviar(self, app, dt: float) -> None:
        self.hora += dt
        self._reloj -= dt
        self._reloj_sala -= dt
        for i in self.invitados:
            i.canal.vaciar()
        if app.pantalla == "sala":
            if self._reloj_sala <= 0:
                self._reloj_sala = 0.5
                for i in self.invitados:
                    i.sabe_partida = None
                    i.canal.enviar(["sala", self.nombres(), app.elegido])
            return
        if self._reloj > 0 or not self.invitados or app.partida is None or app.mundo is None:
            return
        self._reloj = max(0.0, self._reloj + 1 / FOTOS)
        secciones = enemigos = None
        for i in self.invitados:
            if i.canal.atrasado or i.enviadas - i.vistas >= EN_CAMINO:
                continue
            if i.sabe_partida is not app.partida:
                i.sabe_partida = app.partida
                i.eventos.clear()
                i.contado.clear()
                i.canal.enviar(["partida", codificar(app.partida.dificultad)])
            if secciones is None:
                datos = foto(app.partida, app.mundo)
                enemigos = [(e, _texto(d)) for e, d in zip(app.mundo.enemigos, datos.pop("enemigos"))]
                secciones = {c: _texto(v) for c, v in datos.items()}
            # Solo lo que cambió desde su foto anterior, y solo los microbios que puede llegar a ver.
            visto = {**secciones, "enemigos": f"[{','.join(self._cercanos(app.partida, i, enemigos))}]"}
            cambios = ",".join(f'"{c}":{v}' for c, v in visto.items() if i.contado.get(c) != v)
            i.contado = visto
            i.enviadas += 1
            i.canal.enviar(f'["foto",{i.enviadas},{self.hora:.4f},{i.entrada},{i.orden},{_texto(i.eventos)},{{{cambios}}}]')
            i.eventos.clear()

    @staticmethod
    def _cercanos(partida, i: Invitacion, enemigos: list) -> list[str]:
        j = partida.jugador(i.numero)
        if j is None or j.estado == "fuera":
            # Mira a un compañero.
            j = next(iter(partida.en_pie()), j)
        return [t for e, t in enemigos if j is None or e.tipo in B.JEFES or math.hypot(e.x - j.x, e.y - j.y) < CERCA]
