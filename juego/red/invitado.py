"""Quien se une: envía sus controles y dibuja una copia del mundo del anfitrión.

Su propia gotita se mueve y dispara aquí mismo, sin esperar a la red. El resto se ve con un pequeño retraso, siempre fluido.
"""

import errno
import math
import select
import socket
import time
from collections import deque

from .. import balance as B
from ..nucleo.mundo import Mundo
from ..nucleo.partida import Partida
from .canal import PUERTO, VERSION, Canal
from .anfitrion import FOTOS
from .codigo import MOVIL, PARTIDA, decodificar, revelar_boris

# Lo que la gotita propia conserva al llegar noticias del anfitrión.
PROPIO = (
    "x", "y", "vx", "vy", "direccion", "correr", "limpia", "ayuda", "corriendo", "rastro", "mira", "estamina", "agotada",
    "dispara", "apunta", "gatillo", "recarga",
)
# Margen máximo, en segundos, para compensar una red irregular.
RETRASO_MAX = 0.25
# Más lejos que esto no es un movimiento: aparece directamente ahí.
SALTO = 160
CONECTAR = 6.0
ERRORES = (ValueError, TypeError, KeyError, IndexError, AttributeError)


class Cuadro:
    """Dónde estaba todo a cierta hora. Se interpreta solo si llega a mostrarse."""

    def __init__(self, hora: float, crudo: dict) -> None:
        self.hora, self._crudo = hora, crudo

    def abrir(self):
        if self._crudo:
            for c, v in self._crudo.items():
                setattr(self, c, v if c in ("sitios", "boris") else decodificar(v))
            self.lugares = {e.id: (e.x, e.y, e.altura, e.cuerpo) for e in self.enemigos}
            self._crudo = None
        return self


class Invitado:
    es_anfitrion = False

    def __init__(self, nombre: str, direccion: str, puerto: int = PUERTO) -> None:
        """Lanza OSError si la dirección no existe."""
        self.nombre, self.numero = nombre, None
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.setblocking(False)
        causa = self._sock.connect_ex((direccion, puerto))
        if causa not in (0, errno.EINPROGRESS, errno.EWOULDBLOCK, getattr(errno, "WSAEWOULDBLOCK", 0)):
            self._sock.close()
            raise OSError(causa, "no se pudo conectar")
        self._limite = time.monotonic() + CONECTAR
        self.canal: Canal | None = None
        self.jugadores: list = []
        self.aviso = "Conectando..."
        # Mensaje final si se corta la conexión.
        self.adios = ""
        self._nueva: Partida | None = None
        self._entrada = self._orden = 0
        # Lo último que se sabe de cada sección, cuáles faltan por aplicar y si hay que repasarlas todas.
        self._datos: dict = {}
        self._frescos: set = set()
        self._repasar = False
        # Fotos por mostrar, la que se ve, la hora que se muestra y la relación entre los relojes de ambos computadores.
        self._cola: deque = deque(maxlen=60)
        self._visible: Cuadro | None = None
        self._t = self._desfase = None
        self._ahora = self._retraso = 0.0
        self._vistas, self._avisar = 0, False
        self._disparos: list = []
        self._salidas: deque = deque(maxlen=240)
        self._ping: float | None = None
        self._sobrante = 0.0
        self._reloj = 0.0

    def nombres(self) -> list[tuple[int, str]]:
        return self.jugadores

    def cerrar(self) -> None:
        if self.canal:
            self.canal.cerrar()
        else:
            self._sock.close()

    @property
    def ping(self) -> int | None:
        """Milisegundos entre lo que se hace y la respuesta del anfitrión."""
        return None if self._ping is None else round(self._ping * 1000)

    # --- Recibir ---

    def recibir(self, app) -> None:
        if self.canal is None:
            self._conectar()
            return
        ultima = None
        for tipo, *datos in self.canal.recibir():
            try:
                if tipo == "hola":
                    self.numero, self.nombre = datos
                elif tipo == "sala":
                    self.jugadores, app.elegido = [tuple(j) for j in datos[0]], max(0, min(2, int(datos[1])))
                    self.aviso = "Esperando a que empiece la partida"
                    ultima = None
                    app.ir_a_sala()
                elif tipo == "partida":
                    # Se estrena con su primera foto: hasta entonces se sigue viendo la anterior.
                    self._nueva = Partida(0, decodificar(datos[0]))
                    self._nueva.por_votos = True
                    self._datos, self._frescos, ultima = {}, set(), None
                elif tipo == "foto" and (app.partida or self._nueva):
                    n, hora, entrada, ultima, eventos, cambios = datos
                    # Cada foto trae solo lo que cambió: ninguna se puede saltar.
                    self._vistas, self._avisar = n, True
                    app.eventos_de_red += decodificar(eventos)
                    self._datos.update(cambios)
                    self._frescos |= cambios.keys()
                    self._encolar(float(hora))
                    self._medir(entrada)
                elif tipo == "adios":
                    self.adios = str(datos[0])[:120]
                    self.canal.cerrar()
            except ERRORES:
                self._mal_mensaje()
        # Una foto anterior a la última orden desharía por un instante lo que el jugador acaba de hacer.
        if ultima is not None and ultima >= self._orden:
            try:
                self._revelar(app)
            except ERRORES:
                self._mal_mensaje()
        if self.canal.cerrado:
            self.adios = self.adios or "Se perdió la conexión con la partida."

    def _medir(self, entrada: int) -> None:
        while self._salidas and self._salidas[0][0] < entrada:
            self._salidas.popleft()
        if self._salidas and self._salidas[0][0] == entrada:
            tardo = time.monotonic() - self._salidas[0][1]
            self._ping = tardo if self._ping is None else self._ping + (tardo - self._ping) * 0.1

    def _encolar(self, hora: float) -> None:
        """Guarda dónde estaba todo a esa hora y estima cuánto varía la demora de la red."""
        self._cola.append(Cuadro(hora, {c: self._datos[c] for c in MOVIL}))
        diferencia = hora - self._ahora
        if self._desfase is None or diferencia > self._desfase:
            self._desfase = diferencia
        else:
            self._desfase += (diferencia - self._desfase) * 0.005
        self._retraso = min(RETRASO_MAX, max(self._desfase - diferencia, self._retraso - 0.0015))

    def _mal_mensaje(self) -> None:
        self.adios = "No se entendió lo que envió el anfitrión."
        self.canal.cerrar()

    def _conectar(self) -> None:
        _, listo, falla = select.select([], [self._sock], [self._sock], 0)
        if listo or falla:
            if self._sock.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR):
                self.adios = "No hay una partida en esa dirección."
            else:
                self.canal = Canal(self._sock, 2_000_000)
                self.canal.enviar(["hola", VERSION, self.nombre])
        elif time.monotonic() > self._limite:
            self.adios = "Nadie respondió. Revisa la dirección y que estén en la misma red."

    def _revelar(self, app) -> None:
        """Pasa a la partida local lo que cambió. Tras una orden se repasa todo: el anfitrión pudo rechazarla."""
        if self._nueva:
            app.partida, app.mundo, self._nueva = self._nueva, None, None
        p, datos = app.partida, self._datos
        dia, fase = p.dia, p.fase
        antes = {j.numero: j for j in p.jugadores} if app.mundo else {}
        cambia = datos.keys() if self._repasar or not app.mundo else self._frescos
        for c in PARTIDA:
            if c in cambia:
                setattr(p, c, decodificar(datos[c]))
        yo = p.jugador(self.numero)
        if yo is None:
            self._repasar = True
            return
        p.activo = yo
        for j in p.jugadores:
            viejo = antes.get(j.numero)
            j.x, j.y, j.vx, j.vy = (viejo.x, viejo.y, viejo.vx, viejo.vy) if viejo else datos["sitios"][str(j.numero)]
        nuevo = app.mundo is None or p.dia != dia
        if nuevo:
            lugares = [j.lugar for j in p.jugadores]
            app.mundo = Mundo(p, app.mapa)
            app.mundo.enemigos.clear()
            for j, lugar in zip(p.jugadores, lugares):
                j.x, j.y, j.vx, j.vy = datos["sitios"][str(j.numero)]
                j.lugar = lugar
            # Lo que se movía en el día anterior ya no interesa.
            while len(self._cola) > 1:
                self._cola.popleft()
            self._visible = self._t = None
        elif yo is not antes.get(yo.numero):
            self._conservar(yo, antes.get(yo.numero), datos["sitios"][str(yo.numero)])
        if nuevo or "objetos" in cambia:
            app.mundo.objetos = decodificar(datos["objetos"])
        self._frescos, self._repasar = set(), False
        if p.fase == "jornada" and (nuevo or fase != "jornada" or app.pantalla != "jornada"):
            app.mostrar_jornada()
        elif p.fase != "jornada" and app.pantalla in ("sala", "cooperativo"):
            # Entró entre un día y otro.
            app.pantalla = p.fase

    @staticmethod
    def _conservar(yo, viejo, sitio: list) -> None:
        """La gotita propia la mueve este computador: del anfitrión solo llegan los empujones y los cambios de lugar."""
        if viejo is None:
            return
        for c in PROPIO:
            setattr(yo, c, getattr(viejo, c))
        if yo.lugar != viejo.lugar:
            yo.x, yo.y, yo.vx, yo.vy = sitio
        if yo.empujones == viejo.empujones:
            yo.empuje = viejo.empuje

    # --- Avanzar y enviar ---

    def avanzar(self, mundo, dt: float) -> None:
        """Mueve la gotita propia y muestra el resto. No decide nada: eso lo hace el anfitrión."""
        try:
            self._mostrar(mundo, dt)
        except ERRORES:
            self._mal_mensaje()
        self._sobrante += dt
        yo = mundo.activo
        while self._sobrante >= B.PASO:
            self._sobrante -= B.PASO
            if yo.en_pie and mundo.partida.fase == "jornada":
                disparo = mundo.predecir(B.PASO)
                if disparo and len(self._disparos) < 8:
                    self._disparos.append([round(v, 3) for v in disparo])
            mundo.mover_balas(B.PASO, decide=False)

    def _mostrar(self, mundo, dt: float) -> None:
        """Recorre las fotos guardadas a velocidad pareja, un poco por detrás de la última.

        Así lo que se ve no depende de que lleguen a tiempo: si la red se vuelve irregular, el margen crece solo.
        """
        if not self._cola or self._desfase is None:
            return
        meta = self._ahora + self._desfase - 1 / FOTOS - self._retraso
        if self._t is None or abs(meta - self._t) > 0.5:
            self._t = meta
        else:
            self._t += dt + (meta - self._t - dt) * min(1.0, dt * 4)
        while len(self._cola) > 1 and self._cola[1].hora <= self._t:
            self._cola.popleft()
        a = self._cola[0].abrir()
        if self._visible is not a:
            self._visible = a
            for c in ("enemigos", "gotas", "escupitajos", "charcos", "ondas"):
                setattr(mundo, c, getattr(a, c))
            revelar_boris(mundo.boris, a.boris)
        else:
            mundo.deslizar_disparos(dt)
        b = self._cola[1].abrir() if len(self._cola) > 1 else a
        k = max(0.0, min(1.0, (self._t - a.hora) / (b.hora - a.hora))) if b is not a else 0.0
        for e in mundo.enemigos:
            desde, hasta = a.lugares[e.id], b.lugares.get(e.id)
            if hasta is None or math.dist(desde[:2], hasta[:2]) > SALTO:
                hasta = desde
            e.x, e.y, e.altura = (desde[i] + (hasta[i] - desde[i]) * k for i in range(3))
            if len(desde[3]) == len(hasta[3]):
                e.cuerpo = [[x + (u - x) * k, y + (v - y) * k] for (x, y), (u, v) in zip(desde[3], hasta[3])]
        for j in mundo.partida.jugadores:
            desde = a.sitios.get(str(j.numero))
            if j is mundo.activo or desde is None:
                continue
            hasta = b.sitios.get(str(j.numero), desde)
            if math.dist(desde[:2], hasta[:2]) > SALTO:
                desde = hasta
            j.x, j.y, j.vx, j.vy = (u + (v - u) * k for u, v in zip(desde, hasta))
        mundo.boris.x, mundo.boris.y = (a.boris[c] + (b.boris[c] - a.boris[c]) * k for c in "xy")

    def ordenar(self, nombre: str, args: list) -> None:
        if self.canal:
            self._orden += 1
            self._repasar = True
            self.canal.enviar(["orden", self._orden, nombre, args])

    def anotar(self, eventos: list) -> None:
        """Los eventos llegan del anfitrión."""

    def enviar(self, app, dt: float) -> None:
        self._ahora += dt
        if self.canal is None or self.numero is None:
            return
        self.canal.vaciar()
        if app.pantalla == "jornada" and app.mundo:
            j = app.partida.activo
            self._entrada += 1
            self._salidas.append((self._entrada, time.monotonic()))
            dx, dy = j.direccion
            largo = max(1.0, math.hypot(dx, dy))
            sitio = [round(v, 3) for v in (j.x, j.y, j.vx, j.vy, dx / largo, dy / largo)]
            self.canal.enviar(["entrada", self._entrada, self._vistas, j.lugar, sitio, [j.correr, j.limpia, j.ayuda], self._disparos])
            self._disparos, self._avisar = [], False
            return
        self._disparos = []
        self._reloj -= dt
        if self._reloj <= 0 or self._avisar:
            self._reloj, self._avisar = 1.0, False
            self.canal.enviar(["sigo", self._vistas])
