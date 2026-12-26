"""Mensajes por TCP sin bloquear el juego: 4 bytes con el largo y JSON comprimido. Nunca ejecuta lo que recibe."""

import json
import socket
import struct
import time
import zlib

PUERTO = 50777
# Cambia cuando dos versiones del juego dejan de entenderse.
VERSION = 7
# Segundos sin noticias para dar por perdida la conexión.
ESPERA = 15.0
_LARGO = struct.Struct(">I")


class Canal:
    def __init__(self, sock: socket.socket, tope: int) -> None:
        """`tope`: tamaño máximo de un mensaje recibido, ya descomprimido."""
        self.sock, self.tope = sock, tope
        sock.setblocking(False)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._entrada, self._salida = bytearray(), bytearray()
        self.ultimo = time.monotonic()
        self.cerrado = False

    @property
    def atrasado(self) -> bool:
        """El otro lado no alcanza a recibir: conviene saltarse una actualización."""
        return len(self._salida) > 0

    def enviar(self, mensaje) -> None:
        """Una lista, o el texto JSON ya armado."""
        if self.cerrado:
            return
        texto = mensaje if isinstance(mensaje, str) else json.dumps(mensaje, separators=(",", ":"))
        datos = zlib.compress(texto.encode(), 1)
        self._salida += _LARGO.pack(len(datos)) + datos
        self.vaciar()

    def vaciar(self) -> None:
        try:
            while self._salida and not self.cerrado:
                del self._salida[:self.sock.send(self._salida)]
        except (BlockingIOError, InterruptedError):
            pass
        except OSError:
            self.cerrar()

    def recibir(self) -> list[list]:
        """Mensajes completos que llegaron. Cierra ante cualquier cosa que no se entienda."""
        try:
            while not self.cerrado:
                datos = self.sock.recv(65536)
                if not datos:
                    self.cerrar()
                    break
                self._entrada += datos
                self.ultimo = time.monotonic()
                if len(self._entrada) > self.tope * 4:
                    self.cerrar()
        except (BlockingIOError, InterruptedError):
            pass
        except OSError:
            self.cerrar()
        mensajes = []
        while len(self._entrada) >= 4:
            largo = _LARGO.unpack_from(self._entrada)[0]
            if largo > self.tope:
                self.cerrar()
                break
            if len(self._entrada) < 4 + largo:
                break
            try:
                abre = zlib.decompressobj()
                texto = abre.decompress(bytes(self._entrada[4:4 + largo]), self.tope)
                if not abre.eof:
                    raise ValueError("mensaje demasiado grande")
                mensaje = json.loads(texto)
                if not isinstance(mensaje, list) or not mensaje or not isinstance(mensaje[0], str):
                    raise ValueError("mensaje sin forma")
            except (ValueError, zlib.error, RecursionError):
                self.cerrar()
                break
            del self._entrada[:4 + largo]
            mensajes.append(mensaje)
        if time.monotonic() - self.ultimo > ESPERA:
            self.cerrar()
        return mensajes

    def cerrar(self) -> None:
        if not self.cerrado:
            self.cerrado = True
            self.sock.close()


def mi_direccion() -> str:
    """IP de este computador en su red. No envía nada: solo pregunta por dónde saldría."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"
