"""Genera las caras del juego (personas, perros y gatos): modela cabezas en 3D, las ilumina y las convierte a pixel art.

Solo hace falta para cambiar las caras; el juego usa los PNG ya guardados en juego/arte/imagenes/.
Necesita numpy y Pillow. Uso: python3 herramientas/generar_caras.py [carpeta] [persona ...] [--previa | --dedos | --ojos | --caras]
"""

import math
import sys
from dataclasses import dataclass
from multiprocessing import Pool
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SALIDA = Path(__file__).parent.parent / "juego" / "arte" / "imagenes"
OJO = np.array([0.335, 0.10, 0.60])
GLOBO = 0.205
BLOQUE = 8192
# Apertura natural de los ojos en las caras completas.
RELAJADO = 0.84
EXPOSICION = 0.42
SATURACION = 1.3
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - 0.47


@dataclass(frozen=True)
class Rasgos:
    piel: tuple
    pelo: tuple
    ropa: tuple
    peinado: str  # corto, rapado, largo, melena
    ancho: float = 1.0
    nariz: float = 1.0
    labios: float = 1.0
    mandibula: float = 1.0
    ceja: float = 1.0
    semilla: int = 1
    barba: float = 0.0  # grosor; 0 es sin barba


PERSONAS = (
    Rasgos((0.80, 0.55, 0.42), (0.13, 0.07, 0.045), (0.90, 0.95, 0.98), "largo", 0.97, 0.92, 1.12, 0.93, 0.9, 1),
    Rasgos((0.62, 0.38, 0.25), (0.045, 0.035, 0.035), (0.45, 0.70, 0.88), "corto", 1.04, 1.10, 1.05, 1.12, 1.25, 2, 0.055),
    Rasgos((0.88, 0.66, 0.56), (0.50, 0.21, 0.08), (0.62, 0.84, 0.90), "largo", 0.96, 0.88, 1.0, 0.92, 0.85, 3),
    Rasgos((0.36, 0.20, 0.13), (0.03, 0.025, 0.025), (0.95, 0.97, 1.0), "rapado", 1.02, 1.18, 1.3, 1.08, 1.1, 4, 0.045),
    Rasgos((0.85, 0.62, 0.50), (0.55, 0.38, 0.17), (0.35, 0.58, 0.80), "melena", 0.99, 0.95, 1.08, 0.96, 0.8, 5),
    Rasgos((0.74, 0.50, 0.36), (0.42, 0.42, 0.44), (0.80, 0.88, 0.94), "corto", 1.03, 1.08, 0.85, 1.05, 1.3, 6, 0.085),
)


# --- Distancias ---

def v(x, y, z):
    return np.array([x, y, z], dtype=np.float32)


def esfera(p, c, r):
    return np.linalg.norm(p - v(*c), axis=-1) - r


def elipse(p, c, r):
    q, r = p - v(*c), v(*r)
    k0 = np.linalg.norm(q / r, axis=-1)
    k1 = np.linalg.norm(q / (r * r), axis=-1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def capsula(p, a, b, ra, rb=None):
    a, b = v(*a), v(*b)
    pa, ba = p - a, b - a
    h = np.clip((pa @ ba) / (ba @ ba), 0, 1)
    return np.linalg.norm(pa - h[..., None] * ba, axis=-1) - (ra + ((rb if rb is not None else ra) - ra) * h)


def unir(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def quitar(a, b, k):
    return -unir(-a, b, k)


def ruido(p, escala, semilla=0):
    """Ruido de valor suave, entre -1 y 1."""
    q = p * escala + semilla * 17.3
    i = np.floor(q).astype(np.int64)
    f = q - i
    f = f * f * (3 - 2 * f)
    total = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                n = (i[..., 0] + dx) * 374761393 + (i[..., 1] + dy) * 668265263 + (i[..., 2] + dz) * 1274126177
                n = (n ^ (n >> 13)) * 1274126177 & 0x7FFFFFFF
                n = (n ^ (n >> 16)) % 10007 / 5003.5 - 1
                peso = (f[..., 0] if dx else 1 - f[..., 0]) * (f[..., 1] if dy else 1 - f[..., 1]) * (f[..., 2] if dz else 1 - f[..., 2])
                total = total + n * peso
    return total.astype(np.float32)


# --- Cabeza ---

def abertura(q, abierto):
    """Negativo dentro de la abertura del ojo, en coordenadas del ojo (x hacia afuera)."""
    x, y = q[..., 0], q[..., 1]
    t = np.clip(x / 0.188, -1, 1)
    caida = 0.012 * t
    arriba = 0.094 * abierto * (1 - np.abs(t + 0.10) ** 2.3 / 1.24).clip(0) ** 0.75 + caida - 0.03 * (1 - abierto)
    abajo = -0.070 * abierto * (1 - np.abs(t - 0.12) ** 2.4 / 1.30).clip(0) ** 0.8 + caida - 0.032 * (1 - abierto)
    return np.maximum(np.maximum(y - arriba, abajo - y), np.abs(x) - 0.188), arriba, abajo


class Cabeza:
    # Radio del iris, forma de la pupila y largo de las pestañas.
    iris, pupila, pestanas = 0.079, "redonda", 1.0

    def abertura(self, q, abierto):
        return abertura(q, abierto)

    def __init__(self, r: Rasgos, abierto: float = 1.0, detalle: bool = False) -> None:
        self.r, self.abierto, self.detalle = r, abierto, detalle

    def piel(self, p):
        r = self.r
        s = p.copy()
        exacto = p.copy()
        exacto[..., 0] = np.abs(p[..., 0]) / r.ancho
        # Simetría redondeada: sin pliegue vertical en el centro de la cara.
        s[..., 0] = np.sqrt(exacto[..., 0] ** 2 + 0.0030)
        d = elipse(s, (0, 0.42, -0.22), (0.86, 0.92, 1.02))
        d = unir(d, elipse(s, (0, -0.12, 0.05), (0.74, 0.86, 0.80)), 0.12)
        d = unir(d, elipse(s, (0, -0.66, 0.16), (0.52 * r.mandibula, 0.42, 0.58)), 0.20)
        d = unir(d, elipse(s, (0.42 * r.mandibula, -0.52, -0.08), (0.20, 0.26, 0.30)), 0.22)
        d = unir(d, elipse(s, (0, -0.98, 0.56), (0.17 * r.mandibula, 0.13, 0.15)), 0.20)
        d = unir(d, esfera(s, (0.47, -0.14, 0.50), 0.19), 0.24)
        d = unir(d, elipse(s, (0.33, -0.42, 0.52), (0.20, 0.24, 0.18)), 0.20)
        # Arco de la ceja y cuenca.
        d = unir(d, capsula(s, (0.12, 0.31, 0.77), (0.50, 0.33, 0.61), 0.065), 0.16)
        d = quitar(d, elipse(s, (0.315, 0.115, 0.93), (0.21, 0.135, 0.17)), 0.13)
        d = quitar(d, esfera(s, (0.95, 0.18, 0.72), 0.22), 0.25)
        # Nariz.
        n = r.nariz
        d = unir(d, capsula(s, (0, 0.22, 0.765), (0, -0.24, 0.955), 0.062, 0.080 * n), 0.13)
        d = unir(d, elipse(s, (0, -0.275, 0.985), (0.098 * n, 0.080, 0.088)), 0.09)
        d = unir(d, elipse(s, (0.108 * n, -0.305, 0.875), (0.052 * n, 0.060, 0.090)), 0.075)
        d = quitar(d, elipse(s, (0.066 * n, -0.368, 0.935), (0.032 * n, 0.024, 0.050)), 0.025)
        # Boca.
        d = unir(d, elipse(s, (0, -0.62, 0.66), (0.27, 0.19, 0.19)), 0.16)
        d = quitar(d, capsula(s, (0, -0.42, 0.93), (0, -0.52, 0.915), 0.022), 0.035)
        d = unir(d, self.labio(exacto), 0.032)
        s = exacto
        x = s[..., 0]
        linea = v(0, 0, 0) + s
        linea[..., 1] = s[..., 1] + 0.602 + 0.007 * np.cos(x * 22) * np.exp(-x * 9) - 0.10 * x * x
        d = quitar(d, capsula(linea, (0, 0, 0.915), (0.205, 0, 0.79), 0.006, 0.004), 0.022)
        # Surco suave de la nariz a la comisura.
        d = quitar(d, capsula(s, (0.185, -0.36, 0.90), (0.285, -0.56, 0.79), 0.010), 0.055)
        # Orejas.
        oreja = elipse(s, (0.885, 0.0, -0.16), (0.075, 0.23, 0.145))
        oreja = quitar(oreja, elipse(s, (0.965, 0.03, -0.11), (0.06, 0.14, 0.08)), 0.04)
        d = unir(d, oreja, 0.05)
        # Cuello.
        d = unir(d, capsula(p, (0, -0.8, -0.30), (0, -2.0, -0.42), 0.43 * r.mandibula, 0.47), 0.16)
        # Párpados: una cáscara sobre el globo con la abertura recortada.
        o = s - OJO
        cascara = np.linalg.norm(o, axis=-1) - (GLOBO + 0.021)
        hueco, arriba, abajo = abertura(o, self.abierto)
        d = unir(d, cascara, 0.035)
        frente = np.maximum(hueco, 0.60 - s[..., 2])
        d = quitar(d, frente, 0.014)
        # Pliegue del párpado superior y bolsa inferior.
        t = np.clip(o[..., 0] / 0.188, -1.1, 1.1)
        pliegue = np.abs(o[..., 1] - (arriba + 0.038 + 0.012 * (1 - t * t)))
        cerca = np.clip(1 - np.abs(t) ** 4, 0, 1) * (s[..., 2] > 0.6)
        d = d + 0.013 * np.exp(-((pliegue / 0.011) ** 2)) * cerca
        bolsa = np.abs(o[..., 1] - (abajo - 0.050 - 0.02 * (1 - t * t)))
        d = d + 0.0045 * np.exp(-((bolsa / 0.014) ** 2)) * cerca
        if self.detalle:
            d = d + (0.00045 * ruido(p, 120, r.semilla) + 0.0005 * ruido(p * v(1, 2.2, 1), 46, r.semilla)) * (d < 0.05)
        return d

    def labio(self, s):
        g = self.r.labios
        sup = elipse(s, (0.075, -0.572, 0.862), (0.125, 0.036 * g, 0.052))
        sup = unir(sup, elipse(s, (0.155, -0.590, 0.815), (0.065, 0.018 * g, 0.04)), 0.03)
        inf = elipse(s, (0, -0.646, 0.858), (0.178, 0.046 * g, 0.057))
        return np.minimum(sup, inf)

    def globo(self, p):
        s = p.copy()
        s[..., 0] = np.abs(p[..., 0]) / self.r.ancho
        # Con la carúncula rosada que llena el lagrimal.
        return unir(esfera(s, OJO, GLOBO), elipse(s, OJO + v(-0.168, -0.014, 0.105), (0.040, 0.034, 0.045)), 0.012)

    def pelo(self, p):
        r = self.r
        if r.peinado == "rapado":
            grosor = 0.015
        else:
            grosor = {"corto": 0.04, "largo": 0.10, "melena": 0.15}[r.peinado]
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        s = p.copy()
        s[..., 0] = np.abs(x) / r.ancho
        ax = s[..., 0]
        # Línea de nacimiento: frente despejada, entradas suaves y patillas.
        raya = 0.10 * np.exp(-(((x - 0.22) / 0.16) ** 2)) if r.peinado in ("largo", "melena") else 0
        frente = 0.77 + raya - 0.30 * np.clip(ax - 0.30, 0, 1) ** 1.3 - 1.5 * np.clip(ax - 0.66, 0, 1)
        borde = frente + 0.016 * ruido(p * v(1, 0.5, 1), 44, r.semilla) + 0.02 * ruido(p, 7, r.semilla)
        nuca = -0.35 + 0.1 * ruido(p, 9, r.semilla)
        mezcla = suave(-0.28, -0.05, z)
        alto = y - (borde * mezcla + nuca * (1 - mezcla))
        # El pelo nace al ras de la piel y gana volumen al alejarse del borde: así no parece un casco.
        volumen = grosor * suave(0.0, 0.26, alto) + 0.012 * suave(-0.01, 0.03, alto) - 0.05 * (1 - suave(-0.05, 0.0, alto))
        d = elipse(s, (0, 0.42, -0.22), (0.87, 0.93, 1.03)) - volumen
        if r.peinado in ("largo", "melena"):
            largo = -1.65 if r.peinado == "largo" else -1.35
            lado = capsula(s, (0.80, 0.55, -0.12), (0.88 if r.peinado == "melena" else 0.80, largo, -0.10), 0.17, 0.22)
            lado = quitar(lado, elipse(s, (0, -0.2, 0.5), (0.80, 1.3, 0.62)), 0.08)
            d = unir(d, lado, 0.14)
        # Mechones: surcos finos a lo largo del pelo.
        if r.peinado != "rapado":
            caida = p * v(24, 1.6, 24) + 1.4 * ruido(p, 4, r.semilla)[..., None]
            d = d + (0.010 * ruido(caida, 1.0, r.semilla) + 0.005 * ruido(caida, 2.3, r.semilla + 3)) * (d < 0.15)
        return d

    def barba(self, p, piel):
        """Barba y bigote: una capa sobre la piel, con patillas y sin tapar los labios."""
        r = self.r
        x, y, z = np.abs(p[..., 0]) / r.ancho, p[..., 1], p[..., 2]
        borde = np.interp(x, (0, 0.10, 0.24, 0.34, 0.54, 0.68, 0.78), (-0.435, -0.42, -0.47, -0.49, -0.40, -0.14, 0.40))
        labios = (np.hypot(x / 0.225, (y + 0.612) / 0.088) - 1) * 0.088
        dentro = np.minimum(np.minimum(borde - y, labios), np.minimum(np.minimum(z + 0.02, 0.83 - x), y + 1.16)) + 0.014 * ruido(p * v(1, 0.6, 1), 40, r.semilla)
        caida = p * v(30, 5, 30)
        mechones = 0.011 * ruido(caida, 1.0, r.semilla) + 0.006 * ruido(caida, 2.3, r.semilla + 3)
        volumen = r.barba * (0.35 + 0.65 * suave(-0.55, -0.85, y)) * suave(0.0, 0.12, dentro) + 0.012 * suave(-0.01, 0.02, dentro) - 0.05 * (1 - suave(-0.04, 0.0, dentro))
        return (piel - volumen + mechones * (piel < 0.15)).astype(np.float32)

    def ropa(self, p):
        d = elipse(p, (0, -2.25, -0.42), (1.75, 0.68, 0.62))
        cuello = np.abs(capsula(p, (0, -1.50, -0.30), (0, -1.72, -0.36), 0.56, 0.62)) - 0.045
        return unir(d, np.maximum(cuello, np.abs(p[..., 1] + 1.62) - 0.12), 0.06) + 0.008 * ruido(p, 6)

    def pintar(self, p, m):
        return pintar_cara(self, p, m)

    def todo(self, p):
        piel, pelo = self.piel(p), self.pelo(p)
        if self.r.barba:
            pelo = np.minimum(pelo, self.barba(p, piel))
        return np.stack([piel, self.globo(p), pelo * 0.75, self.ropa(p)], -1)

    def d(self, p):
        return self.todo(p).min(-1)


# --- Perros y gatos ---

@dataclass(frozen=True)
class Pelaje:
    especie: str  # perro, gato
    pelo: tuple
    claro: tuple  # hocico, pecho y manchas claras
    oscuro: tuple  # orejas y marcas
    dibujo: str  # liso, antifaz, rayas, siames
    collar: tuple
    nariz: tuple = (0.05, 0.04, 0.045)
    orejas: str = "caidas"  # caidas, erguidas
    lengua: bool = False
    semilla: int = 1
    ancho: float = 1.0

    @property
    def piel(self):
        """Borde del ojo y párpado, para los rellenos que comparte con las personas."""
        return (0.16, 0.11, 0.10)


MASCOTAS = (
    Pelaje("perro", (0.80, 0.50, 0.22), (0.95, 0.80, 0.58), (0.52, 0.27, 0.10), "liso", (0.85, 0.12, 0.16), lengua=True, semilla=11),
    Pelaje("perro", (0.17, 0.18, 0.21), (0.93, 0.93, 0.92), (0.10, 0.10, 0.12), "antifaz", (0.10, 0.45, 0.85), orejas="erguidas", semilla=12),
    Pelaje("gato", (0.88, 0.49, 0.18), (0.97, 0.88, 0.76), (0.60, 0.24, 0.06), "rayas", (0.10, 0.55, 0.50), nariz=(0.80, 0.38, 0.36), semilla=13),
    Pelaje("gato", (0.90, 0.83, 0.72), (0.97, 0.94, 0.88), (0.25, 0.16, 0.12), "siames", (0.55, 0.20, 0.65), nariz=(0.22, 0.13, 0.12), semilla=14),
)


# Se agregaron cuando el mapa creció. Van después para no cambiar los números de las anteriores.
NUEVAS = (
    Rasgos((0.52, 0.31, 0.20), (0.025, 0.02, 0.03), (0.98, 0.84, 0.45), "melena", 1.0, 1.05, 1.25, 0.97, 1.05, 7),
    Rasgos((0.90, 0.70, 0.60), (0.80, 0.62, 0.30), (0.55, 0.45, 0.75), "corto", 1.0, 1.0, 0.92, 1.10, 0.9, 8, 0.06),
    Pelaje("perro", (0.94, 0.90, 0.82), (0.99, 0.97, 0.94), (0.72, 0.52, 0.34), "liso", (0.10, 0.55, 0.35), lengua=True, semilla=15),
    Pelaje("perro", (0.42, 0.24, 0.13), (0.90, 0.72, 0.50), (0.20, 0.11, 0.06), "antifaz", (0.90, 0.55, 0.10), orejas="erguidas", semilla=16),
    Pelaje("gato", (0.12, 0.12, 0.14), (0.22, 0.22, 0.25), (0.05, 0.05, 0.06), "liso", (0.85, 0.15, 0.20), nariz=(0.10, 0.08, 0.09), semilla=17),
    Pelaje("gato", (0.58, 0.60, 0.64), (0.94, 0.94, 0.95), (0.26, 0.28, 0.33), "rayas", (0.95, 0.70, 0.15), nariz=(0.75, 0.42, 0.42), semilla=18),
)


class Mascota:
    """Cabeza de perro o gato con los ojos en el mismo lugar que las personas: sirven las mismas escenas."""

    def __init__(self, r: Pelaje, abierto: float = 1.0, detalle: bool = False) -> None:
        # Ojos bien abiertos, más que los de las personas.
        self.r, self.abierto, self.detalle = r, min(1.0, abierto * 1.2), detalle
        self.perro = r.especie == "perro"
        self.iris = 0.105
        self.pupila = "redonda" if self.perro else "rendija"
        # Largo de las pestañas respecto de las humanas.
        self.pestanas = 0.35 if self.perro else 0.0

    def abertura(self, q, abierto):
        x, y = q[..., 0], q[..., 1]
        t = np.clip(x / 0.178, -1, 1)
        # Los gatos tienen el ojo rasgado hacia arriba y afuera.
        caida = (-0.008 if self.perro else 0.030) * t
        arriba = 0.118 * abierto * (1 - np.abs(t) ** 2.2).clip(0) ** 0.62 + caida - 0.03 * (1 - abierto)
        abajo = -0.100 * abierto * (1 - np.abs(t) ** 2.2).clip(0) ** 0.66 + caida - 0.032 * (1 - abierto)
        return np.maximum(np.maximum(y - arriba, abajo - y), np.abs(x) - 0.178), arriba, abajo

    def simetrico(self, p):
        s = p.copy()
        s[..., 0] = np.sqrt(p[..., 0] ** 2 + 0.0012)
        return s

    def mechas(self, p):
        """Pelos que nacen en el entrecejo y se abren hacia los lados."""
        dx, dy = p[..., 0], p[..., 1] + 0.12
        ang, r = np.arctan2(dy, dx), np.hypot(dx, dy)
        giro = ang + 0.10 * ruido(p, 7, self.r.semilla)
        # Coseno y seno evitan el corte del ángulo en la mitad izquierda.
        q = np.stack([np.cos(giro) * 26, np.sin(giro) * 26, r * 13 + p[..., 2] * 6], -1)
        return 0.6 * ruido(q, 1.0, self.r.semilla) + 0.4 * ruido(q * v(2.6, 2.6, 1.7), 1.0, self.r.semilla + 2)

    def pelo(self, p):
        s = self.simetrico(p)
        if self.perro:
            d = elipse(s, (0, 0.06, -0.16), (0.76, 0.74, 0.86))
            d = unir(d, elipse(s, (0.36, -0.22, 0.22), (0.36, 0.38, 0.42)), 0.16)
            d = unir(d, capsula(s, (0, 0.10, 0.60), (0, -0.20, 0.92), 0.12, 0.17), 0.16)
            # Hocico, belfos y mentón.
            d = unir(d, capsula(s, (0, -0.30, 0.66), (0, -0.32, 1.10), 0.27, 0.19), 0.12)
            d = unir(d, elipse(s, (0.115, -0.43, 1.02), (0.150, 0.150, 0.22)), 0.05)
            d = unir(d, elipse(s, (0, -0.60, 0.86), (0.16, 0.10, 0.24)), 0.05)
            d = unir(d, elipse(s, (0.27, 0.30, 0.56), (0.13, 0.07, 0.10)), 0.10)
        else:
            d = elipse(s, (0, 0.04, -0.12), (0.84, 0.70, 0.84))
            d = unir(d, elipse(s, (0.44, -0.20, 0.16), (0.38, 0.34, 0.42)), 0.16)
            d = unir(d, capsula(s, (0, 0.12, 0.62), (0, -0.16, 0.80), 0.10, 0.10), 0.14)
            d = unir(d, elipse(s, (0.105, -0.335, 0.76), (0.150, 0.118, 0.15)), 0.045)
            d = unir(d, elipse(s, (0, -0.47, 0.70), (0.13, 0.09, 0.13)), 0.05)
        # Cuenca y párpados sobre el globo.
        d = quitar(d, elipse(s, (0.325, 0.105, 0.98), (0.17, 0.14, 0.20)), 0.12)
        o = s - OJO
        d = unir(d, np.linalg.norm(o, axis=-1) - (GLOBO + 0.020), 0.05)
        d = quitar(d, np.maximum(self.abertura(o, self.abierto)[0], 0.58 - s[..., 2]), 0.014)
        d = unir(d, self.oreja(s), 0.05)
        # Cuello y pecho peludos.
        d = unir(d, capsula(s, (0, -0.55, -0.30), (0, -1.7, -0.30), 0.52, 0.74), 0.12)
        return d + (0.004 + 0.012 * suave(0.55, 0.95, np.abs(p[..., 0]))) * self.mechas(p) * (d < 0.1) * suave(0.16, 0.24, np.linalg.norm(o[..., :2], axis=-1))

    def oreja(self, s):
        x, y, z = s[..., 0], s[..., 1], s[..., 2]
        if self.r.orejas == "caidas" and self.perro:
            d = capsula(s, (0.62, 0.52, -0.08), (0.92, 0.20, 0.04), 0.13, 0.17)
            return unir(d, elipse(s, (0.95, -0.16, 0.08), (0.17, 0.46, 0.12)), 0.12)
        base, punta, ancho = ((0.50, 0.42), (0.63, 1.06), 0.27) if self.perro else ((0.53, 0.38), (0.72, 1.03), 0.34)
        # Triángulo de lados algo curvos que se afina hacia la punta.
        t = (y - base[1]) / (punta[1] - base[1])
        eje = base[0] + (punta[0] - base[0]) * t
        medio = ancho * np.clip(1 - t, 0, 1.3) ** 0.8
        fondo = z + 0.05 + 0.10 * t
        cuerpo = np.maximum(np.abs(x - eje) - medio, y - punta[1]) * 0.75
        d = -unir(-cuerpo, -(np.abs(fondo) - 0.11 * np.clip(1.10 - t, 0.02, 1.2)), 0.03)
        # Interior ahuecado.
        hueco = np.maximum((np.abs(x - eje) - medio * 0.62) * 0.75, np.maximum(-t + 0.05, t - 0.80) * 0.5)
        return quitar(d, np.maximum(hueco, 0.0 - fondo), 0.04)

    def piel(self, p):
        """Nariz, boca y lengua: lo que no lleva pelo."""
        s = self.simetrico(p)
        if self.perro:
            d = elipse(s, (0, -0.205, 1.255), (0.125, 0.085, 0.085))
            d = unir(d, elipse(s, (0.075, -0.225, 1.235), (0.070, 0.060, 0.075)), 0.04)
            d = quitar(d, elipse(s, (0.062, -0.228, 1.325), (0.026, 0.020, 0.04)), 0.015)
            d = quitar(d, capsula(s, (0, -0.24, 1.35), (0, -0.33, 1.32), 0.006), 0.012)
            if self.r.lengua:
                l = elipse(p, (0, -0.70, 1.10), (0.095, 0.20, 0.045))
                d = np.minimum(d, quitar(l, capsula(p, (0, -0.5, 1.16), (0, -0.83, 1.15), 0.006), 0.02))
            return d
        d = elipse(s, (0, -0.205, 0.905), (0.075, 0.042, 0.045))
        d = unir(d, elipse(s, (0, -0.240, 0.905), (0.030, 0.035, 0.035)), 0.03)
        return quitar(d, elipse(s, (0.042, -0.222, 0.945), (0.016, 0.010, 0.02)), 0.010)

    def globo(self, p):
        return esfera(self.simetrico(p), OJO, GLOBO)

    def ropa(self, p):
        """Collar con placa."""
        q = p.copy()
        q[..., 1] = p[..., 1] + 0.22 * (p[..., 2] + 0.3)
        d = np.maximum(np.abs(np.linalg.norm((q - v(0, 0, -0.30))[..., [0, 2]], axis=-1) - 0.64) - 0.05, np.abs(q[..., 1] + 0.80) - 0.055)
        return np.minimum(d, elipse(p, (0, -1.10, 0.46), (0.085, 0.085, 0.03)))

    def todo(self, p):
        return np.stack([self.piel(p), self.globo(p), self.pelo(p) * 0.72, self.ropa(p)], -1)

    def d(self, p):
        return self.todo(p).min(-1)

    def pintar(self, p, m):
        r, s = self.r, self.simetrico(p)
        x, y, z = s[:, 0], s[:, 1], s[:, 2]
        pelo, claro, oscuro = (np.array(c, np.float32) ** 1.4 for c in (r.pelo, r.claro, r.oscuro))
        onda = 0.05 * ruido(p, 6, r.semilla) + 0.02 * self.mechas(p)

        def mezclar(base, color, k):
            return base + (color - base) * np.clip(k, 0, 1)[:, None]

        hocico = 1 - suave(0.24, 0.36, np.hypot(x * 0.95, (y + 0.42) * (1.0 if self.perro else 1.25)) + onda)
        oreja = suave(0.40, 0.52, y + onda) * suave(0.26, 0.40, x) if r.orejas == "erguidas" or not self.perro else suave(0.70, 0.80, x + 0.3 * (y > 0.2) * (y - 0.2) + onda)
        pecho = 1 - suave(-0.95, -0.70, y + onda)
        base = np.tile(pelo, (len(p), 1))
        if r.dibujo == "liso":
            base = mezclar(base, claro, hocico * 0.8 + pecho * 0.6)
            base = mezclar(base, oscuro, oreja * 0.85)
        elif r.dibujo == "antifaz":
            # Franja blanca en la frente, hocico y pecho blancos.
            franja = (1 - suave(0.05, 0.10, x - 0.05 * suave(0.3, 0.7, y) + onda)) * (z > 0)
            base = mezclar(base, claro, np.maximum(np.maximum(hocico, franja), pecho))
            cejas = np.exp(-((x - 0.27) / 0.075) ** 2 - ((y - 0.33) / 0.045) ** 2)
            base = mezclar(base, np.array((0.62, 0.30, 0.10), np.float32), cejas * 1.2)
        elif r.dibujo == "rayas":
            base = mezclar(base, claro, hocico + pecho * 0.8)
            frente = suave(0.30, 0.36, y + onda) * (1 - suave(0.40, 0.50, x)) * suave(0.25, 0.65, np.cos((x + onda * 0.4) * 46))
            lados = suave(0.50, 0.58, x) * (1 - suave(0.20, 0.30, y)) * suave(0.25, 0.65, np.cos((y + 0.30 * x + onda) * 32)) * suave(-0.80, -0.65, y)
            base = mezclar(base, oscuro, np.maximum(frente, lados) * 0.85)
        else:
            mascara = 1 - suave(0.34, 0.66, np.hypot(x * 0.95, (y + 0.10) * 0.95) + onda)
            base = mezclar(base, oscuro, np.maximum(mascara * 0.85, oreja * 0.95))
        # Interior rosado de las orejas erguidas.
        if not (self.perro and r.orejas == "caidas"):
            t = (y - 0.40) / 0.64
            eje = (0.50 + 0.13 * t) if self.perro else (0.53 + 0.19 * t)
            medio = (0.27 if self.perro else 0.34) * np.clip(1 - t, 0, 1) ** 0.8 * 0.58
            dentro = (1 - suave(0.75, 1.0, np.abs(x - eje) / np.maximum(medio, 0.01))) * suave(0.10, 0.25, t) * (1 - suave(0.65, 0.80, t)) * (z < 0.25)
            base = mezclar(base, np.array((0.78, 0.45, 0.40), np.float32), dentro * 0.75)
        base = base * (1 + 0.42 * self.mechas(p))[:, None]
        if self.detalle:
            # De cerca se ven los pelos uno a uno.
            ang, lejos = np.arctan2(p[:, 1] + 0.12, p[:, 0]), np.hypot(p[:, 0], p[:, 1] + 0.12)
            fino = ruido(np.stack([ang * 95 + 1.5 * ruido(p, 14), lejos * 16, z * 0], -1), 1.0, 5)
            base *= (1 + 0.38 * fino)[:, None]
        # Borde oscuro del ojo, y boca.
        borde = self.abertura(s - OJO, self.abierto)[0]
        k = (1 - suave(0.012, 0.034, borde)) * (z > 0.5) * (np.abs(x - OJO[0]) < 0.21)
        base = mezclar(base, np.array((0.030, 0.022, 0.022), np.float32), k * 0.95)
        if self.perro:
            linea = np.abs(y + 0.535 + 0.55 * np.clip(x - 0.10, -0.1, 0.2) ** 2 * 4 - 0.18 * x)
            boca = np.exp(-((linea / 0.014) ** 2)) * (1 - suave(0.21, 0.27, x)) * (z > 0.8)
            surco = np.exp(-((x - 0.034) / 0.010) ** 2) * (y > -0.50) * (y < -0.27) * (z > 1.0)
        else:
            # La boca del gato: dos curvas que nacen bajo la nariz.
            linea = np.abs(y + 0.400 - 0.10 * (1 - np.cos(np.clip(x / 0.19, 0, 1) * math.pi)) * 0.5 + 0.055 * np.sin(np.clip(x / 0.19, 0, 1) * math.pi))
            boca = np.exp(-((linea / 0.011) ** 2)) * (1 - suave(0.17, 0.21, x)) * (z > 0.7)
            surco = np.exp(-((x - 0.034) / 0.009) ** 2) * (y > -0.40) * (y < -0.25) * (z > 0.7)
        base = mezclar(base, np.array((0.05, 0.025, 0.025), np.float32), np.maximum(boca, surco) * 0.9)
        brillo, dureza = np.full(len(p), 0.07), np.full(len(p), 14.0)

        piel = m == 0
        base[piel] = np.array(r.nariz, np.float32) * (1 + 0.15 * ruido(p[piel], 60))[:, None]
        lengua = piel & (y < -0.42)
        base[lengua] = v(0.80, 0.27, 0.30)
        brillo[piel], dureza[piel] = 0.55, 45
        globo = m == 1
        base[globo], brillo[globo], dureza[globo] = v(0.66, 0.62, 0.57), 0.5, 160
        collar = m == 3
        base[collar] = np.array(r.collar) * 0.8
        base[collar & (y < -0.98) & (x < 0.10)] = v(0.85, 0.62, 0.15)
        brillo[collar], dureza[collar] = 0.3, 40
        return base, brillo, dureza


def bigotes(rgb, c, ancho, alto, centro, escala):
    """Bigotes claros, finos y algo caídos, sobre la imagen terminada."""
    k, azar = 4, np.random.default_rng(c.r.semilla)
    img = Image.new("L", (ancho * k, alto * k), 0)
    lapiz = ImageDraw.Draw(img)
    x0, y0, largo = (0.17, -0.42, 0.34) if c.perro else (0.17, -0.33, 0.68)
    for lado in (-1, 1):
        for i in range(4):
            a, l = 0.30 - i * 0.20 + azar.normal(0, 0.03), largo * azar.uniform(0.85, 1.1)
            puntos = []
            for q in np.linspace(0, 1, 14):
                x = lado * (x0 + 0.02 * i + l * q * math.cos(a))
                y = y0 - 0.035 * i + l * q * math.sin(a) - 0.16 * l * q * q
                puntos.append((((x - centro[0]) * escala + ancho / 2) * k, (alto / 2 - (y - centro[1]) * escala) * k))
            for a_, b_, q in zip(puntos, puntos[1:], np.linspace(1, 0.35, 13)):
                lapiz.line([a_, b_], fill=255, width=max(2, round(0.010 * escala * q * k)))
    a = np.array(img.resize((ancho, alto), Image.Resampling.BOX), np.float32)[..., None] / 255
    tono = np.array([0.20, 0.17, 0.16]) if c.perro and c.r.dibujo == "liso" else np.array([1.0, 1.0, 1.0])
    return rgb * (1 - a * 0.8) + tono * a * 0.8


def cabeza(i, abierto=1.0, detalle=False):
    """Cabeza número `i`: personas, mascotas y las que se agregaron después."""
    r = (*PERSONAS, *MASCOTAS, *NUEVAS)[i]
    return (Cabeza if isinstance(r, Rasgos) else Mascota)(r, abierto, detalle)


class Dedo:
    """Dedo con la punta hacia arriba y la uña hacia la cámara."""

    detalle = True

    def __init__(self, pulgar: bool) -> None:
        self.g = 1.18 if pulgar else 1.0

    def carne(self, p):
        g = self.g
        q = p * v(1, 1, 1.12)
        d = capsula(q, (0, 0.62, 0), (0, 0.0, 0), 0.315 * g, 0.355 * g)
        d = unir(d, capsula(q, (0, 0.0, 0), (0, -2.6, -0.05), 0.345 * g, 0.40 * g), 0.12)
        for y in (-0.12, -1.55):
            d = unir(d, elipse(q, (0, y, 0.03), (0.385 * g, 0.24, 0.37 * g)), 0.12)
            for k in (-0.075, 0.0, 0.075):
                surco = np.abs(p[..., 1] - y - k - 0.02 * np.cos(p[..., 0] * 7 + k * 40)) / 0.013
                d = d + 0.010 * np.exp(-(surco ** 2)) * np.clip(1 - (p[..., 0] / (0.27 * g)) ** 2, 0, 1) * (p[..., 2] > 0)
        # Lecho de la uña hundido, con su reborde.
        d = quitar(d, elipse(p, (0, 0.60, 0.36 * g), (0.235 * g, 0.325, 0.10)), 0.045)
        return d + 0.0025 * ruido(p, 28) * (d < 0.05) + 0.002 * ruido(p * v(1, 2.5, 1), 60) * (d < 0.05)

    def una(self, p):
        g = self.g
        # Placa curva: un cilindro ancho recortado con forma de uña.
        placa = np.abs(np.linalg.norm((p - v(0, 0, -0.115 * g))[..., [0, 2]], axis=-1) - 0.405 * g - 0.02 * np.cos(p[..., 1] * 3 - 1.8)) - 0.012
        forma = elipse(p, (0, 0.64, 0.3), (0.222 * g, 0.335, 0.6))
        return -unir(-placa, -forma, 0.02)

    def todo(self, p):
        lejos = np.full(p.shape[:-1], 9.0, np.float32)
        return np.stack([self.carne(p), self.una(p) * 0.8, lejos], -1)

    def d(self, p):
        return self.todo(p).min(-1)

    def pintar(self, p, m):
        tono = np.array((0.84, 0.60, 0.48), np.float32) ** 1.25
        base = np.tile(tono, (len(p), 1)) * (1 + 0.06 * ruido(p, 5) + 0.04 * ruido(p, 24))[:, None]
        rojo = np.exp(-(((p[:, 1] - 0.85) / 0.25) ** 2)) + 0.7 * np.exp(-(((p[:, 1] + 0.12) / 0.2) ** 2))
        base *= 1 + rojo[:, None] * v(0.06, -0.16, -0.14)
        una = m == 1
        q = p[una]
        rosa = np.tile(v(0.86, 0.58, 0.52), (len(q), 1)) * (1 + 0.03 * ruido(q * v(60, 2, 1), 1.0))[:, None]
        luna = np.clip(1 - np.hypot(q[:, 0] / 0.15, (q[:, 1] - 0.32) / 0.10), 0, 1) ** 0.5
        punta = suave(0.86, 0.89, q[:, 1] + 0.5 * q[:, 0] ** 2)
        mezcla = np.maximum(luna * 0.6, punta)[:, None]
        base[una] = rosa * (1 - mezcla) + v(0.93, 0.89, 0.84) * mezcla
        return base, np.where(una, 0.45, 0.13), np.where(una, 70.0, 22.0)


def dedo(pulgar, k=3):
    ancho, alto = (116, 280) if pulgar else (100, 300)
    escala = ancho / 0.96 if pulgar else ancho / 0.86
    lineal, mat, _ = render(Dedo(pulgar), ancho * k, alto * k, (0, 1.02 - alto / 2 / escala), escala * k)
    rgb, lleno = revelar(lineal), (mat >= 0)[..., None]
    alfa = reducir(lleno.astype(float), k)
    rgb = reducir(np.where(lleno, rgb, 0), k) / np.maximum(alfa, 1e-3)
    return np.concatenate([pixelar(rgb, 40, 0.035), alfa > 0.5], -1)


def normalizar(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)


def suave(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def render(c: Cabeza, ancho, alto, centro, escala):
    """Devuelve color lineal, material (0 piel, 1 globo, 2 pelo, 3 ropa, -1 fondo) y puntos."""
    j, i = np.meshgrid(np.arange(ancho), np.arange(alto))
    x = (j + 0.5 - ancho / 2) / escala + centro[0]
    y = -(i + 0.5 - alto / 2) / escala + centro[1]
    # Teleobjetivo: poca perspectiva, como un retrato.
    ojo = v(centro[0] * 0.6, centro[1] * 0.6 + 0.02, 7.0)
    destino = np.stack([x, y, np.full_like(x, 0.8, dtype=float)], -1).astype(np.float32)
    rayos = normalizar(destino - ojo).reshape(-1, 3).astype(np.float32)
    # Por bloques pequeños: caben en la memoria caché y va mucho más rápido.
    partes = [_trazar(c, ojo, rayos[k:k + BLOQUE]) for k in range(0, len(rayos), BLOQUE)]
    color, material, puntos = (np.concatenate(q) for q in zip(*partes))
    return color.reshape(alto, ancho, 3), material.reshape(alto, ancho), puntos.reshape(alto, ancho, 3)


def _trazar(c: Cabeza, ojo, rayo):
    n = len(rayo)
    t = np.full(n, 5.2, np.float32)
    vivos = np.arange(n)
    for _ in range(110):
        d = c.d(ojo + rayo[vivos] * t[vivos, None])
        t[vivos] += d * 0.72
        vivos = vivos[(np.abs(d) > 0.0006) & (t[vivos] < 9.5)]
        if len(vivos) == 0:
            break
    toca = t < 9.4
    color = np.zeros((n, 3), np.float32)
    material = np.full(n, -1)
    if not toca.any():
        return color, material, ojo + rayo * t[:, None]
    p = (ojo + rayo * t[:, None])[toca]
    material[toca] = c.todo(p).argmin(-1)
    m = material[toca]

    e = 0.0022 if c.detalle else 0.004
    N = np.stack([c.d(p + v(*o)) - c.d(p - v(*o)) for o in ((e, 0, 0), (0, e, 0), (0, 0, e))], -1)
    N = normalizar(N)
    V = -rayo[toca]

    def sombra(L):
        s, k = np.ones(len(p), np.float32), np.full(len(p), 0.03, np.float32)
        for _ in range(26):
            d = c.d(p + N * 0.006 + L * k[:, None])
            s = np.minimum(s, 4.0 * d / k)
            k += np.clip(d, 0.018, 0.16)
        return np.clip(s, 0, 1)

    ao = np.zeros(len(p), np.float32)
    for q, peso in ((0.03, 0.9), (0.08, 0.8), (0.17, 0.55), (0.30, 0.35)):
        ao += peso * np.clip(q - c.d(p + N * q), 0, q) / q
    ao = np.clip(1 - 0.62 * ao, 0.12, 1)

    base, brillo, dureza = c.pintar(p, m)
    clave, relleno, contra = normalizar(v(-0.42, 0.55, 1.0)), normalizar(v(0.9, 0.12, 0.75)), normalizar(v(0.7, 0.5, -0.75))
    s = sombra(clave)
    piel = (m == 0)[:, None]
    nl = (N @ clave)[:, None]
    # La piel deja pasar algo de luz roja en el borde de las sombras.
    difusa = np.where(piel, np.clip((nl + v(0.32, 0.14, 0.09)) / (1 + v(0.32, 0.14, 0.09)), 0, 1), np.clip(nl, 0, 1))
    paso = np.where(piel, s[:, None] ** v(0.65, 1.0, 1.12), s[:, None])
    luz = difusa * paso * v(2.35, 2.22, 2.05)
    luz += np.clip((N @ relleno)[:, None] * 0.6 + 0.4, 0, 1) * v(0.42, 0.52, 0.62) * ao[:, None]
    luz += np.clip(N[:, 1:2] * 0.5 + 0.5, 0, 1) * v(0.42, 0.48, 0.54) * ao[:, None]
    luz += np.clip(N @ contra, 0, 1)[:, None] ** 2 * v(0.55, 0.70, 0.85) * ao[:, None]
    # Rebote cálido en zonas ocultas de la piel.
    luz += piel * (1 - ao[:, None]) * v(0.16, 0.05, 0.03)
    out = base * luz
    for L, fuerza in ((clave, s), (relleno, ao * 0.35)):
        H = normalizar(L + V)
        nh = np.clip((N * H).sum(-1), 0, 1)
        fresnel = 0.35 + 0.65 * (1 - np.clip((V * H).sum(-1), 0, 1)) ** 4
        out += (brillo * nh ** dureza * fuerza * fresnel * np.clip(N @ L + 0.1, 0, 1) * 2.2)[:, None] * v(1, 1, 1)
    color[toca] = out
    return color, material, ojo + rayo * t[:, None]


def pintar_cara(c: Cabeza, p, m):
    """Color propio, brillo y dureza del brillo en cada punto."""
    r = c.r
    s = p.copy()
    s[:, 0] = np.abs(p[:, 0]) / r.ancho
    x, y, z = s[:, 0], s[:, 1], s[:, 2]
    tono = np.array(r.piel, np.float32) ** 1.25
    base = np.tile(tono, (len(p), 1))
    manchas = ruido(p, 5, r.semilla) * 0.05 + ruido(p, 22, r.semilla + 1) * 0.035 + ruido(p, 75, r.semilla + 2) * 0.03
    base *= (1 + manchas)[:, None]
    # Rubor en mejillas, nariz y orejas.
    rubor = np.exp(-(((x - 0.44) / 0.20) ** 2 + ((y + 0.26) / 0.17) ** 2)) * 0.55
    rubor += np.exp(-((x / 0.13) ** 2 + ((y + 0.29) / 0.10) ** 2)) * 0.45 + (x > 0.84) * 0.35
    base *= 1 + rubor[:, None] * v(0.10, -0.20, -0.18)
    # Ojeras y párpado algo más oscuros.
    o = s - OJO
    ojera = np.exp(-((o[:, 0] / 0.20) ** 2 + ((o[:, 1] + 0.02) / 0.13) ** 2)) * (z > 0.5)
    base *= 1 - ojera[:, None] * v(0.10, 0.18, 0.15)
    # Labios.
    d = c.labio(s)
    boca = (1 - suave(0.0, 0.016, d)) * (z > 0.7)
    # También la zona entre ambos labios, para que no asome piel en la unión.
    entre = (1 - suave(0.016, 0.028, np.abs(y + 0.602 - 0.10 * x * x))) * (1 - suave(0.17, 0.21, x)) * (z > 0.7)
    boca = np.maximum(boca, entre) * 0.85
    rojo = tono * v(0.90, 0.52, 0.54) + v(0.035, 0.0, 0.01)
    grietas = 1 + 0.10 * ruido(p * v(60, 6, 6), 1.0)
    base = base * (1 - boca[:, None]) + rojo * boca[:, None] * grietas[:, None]
    linea = np.abs(y + 0.602 - 0.10 * x * x + 0.007 * np.cos(x * 22) * np.exp(-x * 9))
    union = np.exp(-((linea / 0.010) ** 2)) * (1 - suave(0.18, 0.225, x)) * (z > 0.7)
    base *= 1 - 0.80 * union[:, None]
    # Cejas: pelos finos dentro de un arco que se afina hacia afuera.
    t = np.clip((x - 0.13) / 0.44, 0, 1)
    arco = 0.285 + 0.085 * np.sin(t * 2.5) - 0.02 * t
    grueso = (0.040 - 0.026 * t ** 1.6) * r.ceja
    dentro = np.exp(-(((y - arco) / np.maximum(grueso, 0.004)) ** 2) * 1.4) * suave(0.105, 0.17, x) * (1 - suave(0.53, 0.59, x)) * (z > 0.3)
    hebra = 0.62 + 0.55 * ruido(np.stack([x * 48 - y * 40, y * 26 + x * 8, z * 0], -1), 1.0, r.semilla)
    ceja = np.clip(dentro * hebra * 1.35, 0, 0.93)
    base = base * (1 - ceja[:, None]) + np.array(r.pelo, np.float32) * 0.75 * ceja[:, None]
    # Sombra de barba.
    if r.mandibula > 1.02:
        barba = suave(-0.36, -0.55, y) * (1 - suave(0.0, 0.03, -d + 0.02) * 0) * (z > -0.1) * 0.30 * (1 - boca)
        barba = barba * (0.8 + 0.4 * ruido(p, 60, 2))
        base *= 1 - barba[:, None] * v(0.75, 0.62, 0.50)
    # Lunares.
    azar = np.random.default_rng(r.semilla)
    for _ in range(5):
        c0 = azar.uniform((-0.55, -0.85), (0.55, -0.1))
        punto = np.exp(-(((p[:, 0] - c0[0]) ** 2 + (p[:, 1] - c0[1]) ** 2) / 0.00022))
        base *= 1 - 0.55 * punto[:, None]
    brillo = (np.where(np.abs(d) < 0.02, 0.22, 0.15) + rubor * 0.10) * (1 - union)
    dureza = np.full(len(p), 26.0)

    globo = m == 1
    if globo.any():
        q = s[globo] - OJO
        venas = np.clip(ruido(np.stack([q[:, 0] * 10, q[:, 1] * 70 + 3 * ruido(q, 30), q[:, 2] * 10], -1), 1.0, r.semilla) - 0.55, 0, 1)
        lejos = suave(0.07, 0.19, np.abs(q[:, 0]))
        base[globo] = v(0.68, 0.65, 0.62) - (venas * lejos)[:, None] * v(0.05, 0.75, 0.70)
        # Carúncula rosada en el lagrimal.
        lagrimal = np.exp(-((np.clip(q[:, 0] + 0.180, 0, 1) / 0.030) ** 2 + ((q[:, 1] + 0.014) / 0.05) ** 2))[:, None]
        base[globo] = base[globo] * (1 - lagrimal) + v(0.78, 0.36, 0.32) * lagrimal
        brillo[globo], dureza[globo] = 0.5, 160
    pelo = m == 2
    if pelo.any():
        q = p[pelo]
        hebras = ruido(q * v(60, 5, 60) + ruido(q, 5)[:, None] * 2, 1.0, r.semilla)
        tinte = np.array(r.pelo, np.float32)
        if r.peinado == "rapado":
            punteado = np.where(q[:, 1] < 0.25, 0.92, 0.55) + 0.25 * ruido(q, 70)
            base[pelo] = tono * (1 - punteado[:, None]) + tinte * punteado[:, None]
        else:
            base[pelo] = tinte * (1.05 + 0.60 * hebras)[:, None]
        # El brillo del pelo forma una banda.
        banda = np.exp(-(((q[:, 1] - 1.02 - 0.05 * hebras) / 0.13) ** 2))
        brillo[pelo], dureza[pelo] = 0.05 + 0.30 * banda * (1 + hebras), 14
    ropa = m == 3
    base[ropa] = np.array(r.ropa) * 0.8
    brillo[ropa] = 0.0
    return base, brillo, dureza


# --- De luz lineal a pixel art ---

def revelar(lineal):
    """Curva de película y gamma."""
    x = np.clip(lineal, 0, None) * EXPOSICION
    x = x * (2.51 * x + 0.03) / (x * (2.43 * x + 0.59) + 0.14)
    x = np.clip(x, 0, 1) ** (1 / 2.2)
    gris = (x @ np.array([0.3, 0.59, 0.11]))[..., None]
    return np.clip(gris + (x - gris) * SATURACION, 0, 1)


def reducir(a, k):
    h, w = a.shape[0] // k, a.shape[1] // k
    return a[:h * k, :w * k].reshape(h, k, w, k, -1).mean((1, 3))


def pixelar(rgb, colores, fuerza=0.045):
    """Paleta corta propia de cada imagen, con trama ordenada entre tonos."""
    h, w, _ = rgb.shape
    img = Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8))
    paleta = np.array(img.quantize(colores, method=Image.Quantize.MEDIANCUT, kmeans=3).getpalette()[:colores * 3]).reshape(-1, 3) / 255
    tramado = rgb + np.tile(BAYER, (h // 4 + 1, w // 4 + 1))[:h, :w, None] * fuerza
    peso = np.array([0.55, 0.77, 0.33])
    d = (((tramado[:, :, None] - paleta[None, None]) * peso) ** 2).sum(-1)
    return paleta[d.argmin(-1)]


def pestanas(tam, curva_sup, curva_inf, largo, grosor, cantidad, color, semilla):
    """Pestañas curvas y agrupadas. Las curvas reciben u de 0 a 1 y dan (x, y, inclinación)."""
    k = 4
    img = Image.new("L", (tam[0] * k, tam[1] * k), 0)
    lapiz, azar = ImageDraw.Draw(img), np.random.default_rng(semilla)
    for curva, sentido, n, escala in ((curva_sup, -1, cantidad, 1.0), (curva_inf, 1, cantidad * 2 // 3, 0.42)):
        for i in range(n):
            u = (i + azar.uniform(0.1, 0.9)) / n
            x, y, inclina = curva(u)
            l = largo * escala * azar.uniform(0.7, 1.12) * (0.55 + 0.45 * math.sin(math.pi * min(1, u * 0.85 + 0.15)))
            dx = inclina * l * 0.75 + azar.normal(0, l * 0.09)
            puntos = []
            for paso in range(9):
                q = paso / 8
                # Bajan un poco y luego se curvan hacia arriba.
                px = x + dx * q ** 1.5
                py = y + sentido * l * (q ** 1.25) - (0.0 if sentido < 0 else 0)
                puntos.append((px * k, py * k))
            for a, b, q in zip(puntos, puntos[1:], np.linspace(1, 0.25, 8)):
                lapiz.line([a, b], fill=255, width=max(1, round(grosor * escala ** 0.5 * q * k)))
    return np.array(img.resize(tam, Image.Resampling.BOX), np.float32)[..., None] / 255


def curvas_parpado(c, escala, cx, cy, abierto=1.0):
    """Bordes de la abertura en píxeles, con u = 0 en el lagrimal (el eje x crece hacia afuera)."""
    def punto(u, cual):
        x = -0.165 + 0.345 * u
        q = np.array([[x, 0.0, 0.0]], np.float32)
        _, arriba, abajo = c.abertura(q, abierto)
        return cx + x * escala, cy - float((arriba if cual else abajo)[0]) * escala, (u - 0.42) * 1.5

    return lambda u: punto(u, True), lambda u: punto(u, False)


def fondo_bano(alto, ancho):
    """Azulejos celestes desenfocados y una ventana clara."""
    y, x = np.mgrid[0:alto, 0:ancho] / alto
    f = np.ones((alto, ancho, 3)) * np.array([0.72, 0.87, 0.95])
    f += (np.exp(-(((x - 0.25) / 0.45) ** 2 + ((y - 0.2) / 0.5) ** 2)) * 0.16)[..., None]
    junta = np.minimum(np.abs((x * 6) % 1 - 0.5), np.abs((y * 6) % 1 - 0.5))
    f -= (suave(0.44, 0.5, 0.5 - np.minimum((x * 6) % 1, (y * 6) % 1)) * 0.07)[..., None] + (junta * 0)[..., None]
    return np.clip(f, 0, 1)


def componer(c, ancho, alto, centro, escala, k):
    lineal, mat, p = render(c, ancho * k, alto * k, centro, escala * k)
    rgb = revelar(lineal)
    rgb = np.where((mat < 0)[..., None], fondo_bano(alto * k, ancho * k), rgb)
    return rgb, mat, p


def iris_foto(rgb, mat, p, c, tinte, k):
    """Pinta iris, pupila y reflejo en los globos de una imagen completa."""
    q = p.copy()
    q[..., 0] = np.abs(p[..., 0]) / c.r.ancho
    dx, dy = q[..., 0] - OJO[0] + 0.004, q[..., 1] - OJO[1] - 0.006
    d = np.hypot(dx, dy)
    ang = np.arctan2(dy, dx)
    zona = mat == 1
    estrias = 0.8 + 0.25 * np.sin(ang * 23) * np.sin(ang * 9 + 1)
    color = np.array(tinte)[None, None] * (estrias * (0.65 + 5.5 * np.clip(-dy, -0.06, 0.06)))[..., None]
    color = np.where((d > c.iris - 0.008)[..., None], color * 0.35, color)
    pupila = np.hypot(dx * 2.6, dy * 0.62) if c.pupila == "rendija" else d
    color = np.where((pupila < c.iris * 0.40)[..., None], 0.02, color)
    iris = (1 - suave(c.iris - 0.003, c.iris + 0.003, d))[..., None] * zona[..., None]
    # Sombra del párpado superior.
    techo = 1 - 0.45 * suave(0.03, 0.09, dy)[..., None] * zona[..., None]
    rgb = (rgb * (1 - iris) + color * iris) * techo
    luz = np.exp(-(((p[..., 0] - np.sign(p[..., 0]) * OJO[0] * c.r.ancho + 0.024) / 0.013) ** 2 + ((dy - 0.030) / 0.014) ** 2))
    return np.clip(rgb + (luz * zona)[..., None] * 0.9, 0, 1)


IRIS = ((0.42, 0.24, 0.10), (0.22, 0.12, 0.06), (0.24, 0.50, 0.36), (0.26, 0.14, 0.08), (0.25, 0.52, 0.72), (0.40, 0.52, 0.58),
        (0.38, 0.19, 0.06), (0.30, 0.60, 0.85), (0.45, 0.62, 0.14), (0.22, 0.55, 0.88),
        (0.20, 0.11, 0.05), (0.30, 0.48, 0.66), (0.30, 0.17, 0.07), (0.55, 0.38, 0.12), (0.78, 0.62, 0.10), (0.30, 0.58, 0.30))


def dibujar_pestanas_cara(rgb, c, ancho, alto, centro, escala, abierto=1.0):
    if isinstance(c, Mascota):
        return bigotes(rgb, c, ancho, alto, centro, escala)
    for lado in (-1, 1):
        cx = ancho / 2 + (lado * OJO[0] * c.r.ancho - centro[0]) * escala
        cy = alto / 2 - (OJO[1] - centro[1]) * escala
        arriba, abajo = curvas_parpado(c, escala, 0, cy, abierto)

        def espejo(curva, lado=lado, cx=cx):
            def f(u):
                x, y, i = curva(u)
                return cx + lado * x, y, lado * i
            return f

        a = pestanas((ancho, alto), espejo(arriba), espejo(abajo), 0.040 * escala, max(0.8, 0.006 * escala), 30, 0, c.r.semilla)
        rgb = rgb * (1 - a * 0.85) + np.array([0.06, 0.04, 0.04]) * a * 0.85
        # Línea oscura al ras de las pestañas.
        capa = Image.new("L", (ancho * 4, alto * 4), 0)
        puntos = [tuple(4 * w for w in espejo(arriba)(u)[:2]) for u in np.linspace(0.02, 1, 40)]
        ImageDraw.Draw(capa).line(puntos, fill=255, width=max(3, round(0.012 * escala * 4)))
        b = np.array(capa.resize((ancho, alto), Image.Resampling.BOX), np.float32)[..., None] / 255
        rgb = rgb * (1 - b * 0.8) + np.array([0.08, 0.05, 0.05]) * b * 0.8
    return rgb


def retrato(i, k=2, tam=(640, 360)):
    """Retrato de frente a pantalla completa."""
    c = cabeza(i, RELAJADO)
    escala, centro = 172 * tam[1] / 360, (0, 0.10)
    rgb, mat, p = componer(c, *tam, centro, escala, k)
    rgb = reducir(iris_foto(rgb, mat, p, c, IRIS[i], k), k)
    rgb = dibujar_pestanas_cara(rgb, c, *tam, centro, escala, RELAJADO)
    return pixelar(rgb, 80, 0.035)


ESPEJO = (128, 118)
ESCALA_ESPEJO, CENTRO_ESPEJO = 62.0, (0, 0.12)


def espejo_mapa(i, abierto):
    """Cara para el espejo del mapa. Con los ojos abiertos deja transparente el hueco del globo."""
    c, k = cabeza(i, abierto), 4
    rgb, mat, p = componer(c, *ESPEJO, CENTRO_ESPEJO, ESCALA_ESPEJO, k)
    globo = reducir((mat == 1).astype(float)[..., None], k)[..., 0]
    solo_piel = np.where((mat == 1)[..., None], np.array(c.r.piel) * 0.5, rgb)
    rgb = reducir(solo_piel, k)
    rgb = dibujar_pestanas_cara(rgb, c, *ESPEJO, CENTRO_ESPEJO, ESCALA_ESPEJO, abierto)
    rgb = pixelar(rgb, 64, 0.03)
    alfa = np.where((globo > 0.55) & (abierto > 0.5), 0.0, 1.0)
    return np.concatenate([rgb, alfa[..., None]], -1)


OJO_ESCALA = 1330.0


def primer_plano(i, k=2):
    """Ojo a pantalla completa: capa del globo y capa de piel con el hueco transparente."""
    c = cabeza(i, detalle=True)
    centro = (-OJO[0] * c.r.ancho, OJO[1] + 0.004)
    ancho, alto = 640, 360
    lineal, mat, p = render(c, ancho * k, alto * k, centro, OJO_ESCALA * k)
    rgb = revelar(lineal)
    globo = mat == 1
    q = p[..., 1] - OJO[1]
    s = p.copy()
    s[..., 0] = np.abs(p[..., 0]) / c.r.ancho - OJO[0]
    s[..., 1] = q
    _, arriba, _ = c.abertura(s, 1.0)
    # Sombra suave del párpado sobre el globo.
    sombra = np.where(globo, 1 - 0.55 * np.exp(-np.clip(arriba - q, 0, 1) / 0.016), 1)[..., None]
    rgb = rgb * sombra
    globo_red = reducir(globo.astype(float)[..., None], k)[..., 0]
    esclera = np.where(globo[..., None], rgb, np.array([0.80, 0.62, 0.58]))
    esclera = reducir(esclera, k)
    # Hacia el lagrimal el globo queda en sombra: ahí asoma la conjuntiva, rosada y no negra.
    x = np.arange(ancho)[None, :] / ancho
    hondo = ((1 - suave(0.20, 0.62, esclera.mean(-1))) * suave(0.60, 0.72, x))[..., None]
    esclera = esclera * (1 - hondo) + np.array([0.74, 0.47, 0.45]) * hondo
    esclera = pixelar(esclera, 24, 0.03)
    piel = reducir(np.where(globo[..., None], np.array(c.r.piel) * 0.45, rgb), k)
    cx, cy = ancho / 2, alto / 2 + 0.004 * OJO_ESCALA
    arriba, abajo = curvas_parpado(c, OJO_ESCALA, 0, cy)
    # Es el ojo derecho de la persona: el lagrimal queda a la derecha de la pantalla.
    def girar(curva):
        def f(u):
            x, y, inclina = curva(u)
            return cx - x * c.r.ancho, y, -inclina
        return f

    a = pestanas((ancho, alto), girar(arriba), girar(abajo), 66 * c.pestanas, 3.6, 78, 0, c.r.semilla)[..., 0] * (c.pestanas > 0)
    piel = pixelar(piel, 44, 0.04)
    tinta = np.array([0.075, 0.05, 0.055])
    alfa = np.maximum(np.where(globo_red > 0.5, 0, 1), a > 0.42)
    piel = np.where((a > 0.42)[..., None], tinta, piel)
    return esclera, np.concatenate([piel, alfa[..., None]], -1)


def guardar(a, ruta):
    Image.fromarray((np.clip(a, 0, 1) * 255).round().astype(np.uint8)).save(ruta, optimize=True)


def _tarea(args):
    que, i, salida = args
    if que == "previa":
        guardar(retrato(i, 1, (426, 240)), salida / f"previa_{i}.png")
    elif que == "dedo":
        guardar(dedo(bool(i)), salida / f"{('indice', 'pulgar')[i]}.png")
    elif que == "cara":
        guardar(retrato(i), salida / f"cara_{i}.png")
    elif que == "espejo":
        guardar(espejo_mapa(i, RELAJADO), salida / f"espejo_{i}.png")
        guardar(espejo_mapa(i, 0.0), salida / f"espejo_{i}_cerrado.png")
    else:
        globo, piel = primer_plano(i)
        guardar(globo, salida / f"globo_{i}.png")
        guardar(piel, salida / f"parpado_{i}.png")
    return f"{que} {i}"


if __name__ == "__main__":
    datos = [a for a in sys.argv[1:] if not a.startswith("--")]
    salida = Path(datos[0]) if datos else SALIDA
    cuales = [int(n) for n in datos[1:]] or range(len(PERSONAS) + len(MASCOTAS) + len(NUEVAS))
    salida.mkdir(parents=True, exist_ok=True)
    if "--dedos" in sys.argv:
        trabajos = [("dedo", i, salida) for i in (0, 1)]
    else:
        tipos = ("previa",) if "--previa" in sys.argv else ("ojo",) if "--ojos" in sys.argv else ("cara", "espejo") if "--caras" in sys.argv else ("cara", "ojo", "espejo")
        trabajos = [(q, i, salida) for i in cuales for q in tipos]
        if not datos[1:] and not {"--previa", "--ojos", "--caras"} & set(sys.argv):
            trabajos += [("dedo", 0, salida), ("dedo", 1, salida)]
    with Pool(6) as grupo:
        for hecho in grupo.imap_unordered(_tarea, trabajos):
            print(hecho, flush=True)
