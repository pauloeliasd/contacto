"""Configuraciones: cambia los parámetros de cada dificultad mientras se juega y los guarda en parametros.py.

Los nombres, las categorías y las explicaciones salen del propio archivo: un parámetro nuevo aparece solo en la pantalla.
"""

import os
import re
from dataclasses import dataclass, fields, replace
from pathlib import Path

import parametros

from . import balance as B

ARCHIVO = Path(parametros.__file__)
_CATEGORIA = re.compile(r"^\s+# --- (.+?) ---")
_LINEA = re.compile(r"^(?P<antes>\s+(?P<campo>\w+)=)(?P<valor>[^#]*?),(?P<despues>\s*(?:#\s*(?P<ayuda>.*))?)$")
# Estos se usan al preparar el día: si se cambian, se notan desde el próximo.
PROXIMO_DIA = {"pacientes_dia_1", "pacientes_por_dia", "pacientes_maximo", "tareas_sorpresa", "probabilidad_infeccion", "umbral_infeccion", "probabilidad_agravar", "jefe_desde", "jefe_cada", "revive_al_dormir"}
# Cambian cuántos microbios corresponden a hoy.
CANTIDAD = {"mobs_dia_1", "mobs_por_dia", "mobs_maximo", "mobs_por_companero"}
_TILDES = {"dia": "día", "dano": "daño", "maximo": "máximo", "minimo": "mínimo", "punteria": "puntería", "solucion": "solución", "infeccion": "infección", "quimico": "químico", "quimicos": "químicos", "companero": "compañero"}
_TIPOS = {f.name: f.type for f in fields(B.Dificultad)}


@dataclass(frozen=True)
class Parametro:
    campo: str
    nombre: str
    ayuda: str
    paso: float
    minimo: float
    maximo: float


def _paso(campo: str) -> float:
    """Cuánto cambia con cada pulsación, según lo grande que sea el valor."""
    valores = [getattr(d, campo) for d in B.DIFICULTADES]
    grande = max(valores)
    if _TIPOS[campo] is int or campo.startswith("dosis_") and campo != "dosis_por_gravedad" or all(float(v).is_integer() for v in valores) and 4 <= grande < 60:
        return 1
    if B.MAXIMOS.get(campo) == 1:
        return 0.05
    return next(p for tope, p in ((0.1, 0.01), (4, 0.1), (20, 0.5), (200, 5), (float("inf"), 20)) if grande < tope)


def _leer(texto: str) -> dict[str, list[Parametro]]:
    """Categorías con sus parámetros, según el primer bloque del archivo."""
    categorias: dict[str, list[Parametro]] = {}
    actual, vistos = "Otros", set()
    for linea in texto.splitlines():
        titulo, m = _CATEGORIA.match(linea), _LINEA.match(linea)
        if titulo:
            # En los títulos largos, lo que sigue a los dos puntos solo aclara.
            actual = titulo[1].split(" (")[0].strip()
            actual = actual.split(":")[0] if len(actual) > 26 else actual
        elif m and _TIPOS.get(m["campo"], str) is not str and m["campo"] not in vistos:
            campo = m["campo"]
            vistos.add(campo)
            nombre = " ".join(_TILDES.get(p, p) for p in campo.split("_"))
            categorias.setdefault(actual, []).append(Parametro(
                campo, nombre[0].upper() + nombre[1:], (m["ayuda"] or "").strip(), _paso(campo), B.MINIMOS.get(campo, 0), B.MAXIMOS.get(campo, 9999),
            ))
    return categorias


def escribir_valores(texto: str, cambios: dict[tuple[str, str], object]) -> str:
    """El archivo con esos valores nuevos, (dificultad, campo): valor. Conserva los comentarios y el orden."""
    bloque, lineas = None, texto.splitlines(keepends=True)
    faltan = dict(cambios)
    for i, linea in enumerate(lineas):
        inicio = re.match(r"^\s*[\"'](.+?)[\"']\s*:\s*dict\(", linea)
        if inicio:
            bloque = inicio[1]
        final = linea[len(linea.rstrip("\r\n")):]
        m = _LINEA.match(linea.rstrip("\r\n"))
        if m and (bloque, m["campo"]) in faltan:
            valor = mostrar(faltan.pop((bloque, m["campo"])), False)
            # Los comentarios siguen alineados si hay espacio para eso.
            sobra = len(m["valor"]) - len(valor)
            despues = m["despues"]
            if "#" in despues:
                hueco = len(despues) - len(despues.lstrip())
                despues = " " * max(2, hueco + sobra) + despues.lstrip()
            lineas[i] = f"{m['antes']}{valor},{despues}{final}"
    if faltan:
        raise ValueError(f"No están en parametros.py: {', '.join(c for _, c in faltan)}")
    return "".join(lineas)


def mostrar(valor, bonito: bool = True) -> str:
    if type(valor) is bool:
        return ("Sí" if valor else "No") if bonito else str(valor)
    texto = f"{valor:.4f}".rstrip("0").rstrip(".") if type(valor) is float else str(valor)
    return texto.replace(".", ",") if bonito else texto


class Ajustes:
    def __init__(self, archivo: Path = ARCHIVO) -> None:
        self.archivo = archivo
        self.categorias: dict[str, list[Parametro]] = {}
        try:
            self.categorias = _leer(archivo.read_text(encoding="utf-8"))
        except OSError:
            pass
        # Como estaba todo al abrir el juego, y lo que ya está escrito en el archivo.
        self.iniciales = list(B.DIFICULTADES)
        self._escritas = list(B.DIFICULTADES)

    def valor(self, i: int, campo: str):
        return getattr(B.DIFICULTADES[i], campo)

    def poner(self, i: int, campo: str, valor) -> bool:
        """Cambia un parámetro de esa dificultad. Falso si queda igual."""
        if valor == self.valor(i, campo):
            return False
        B.DIFICULTADES[i] = replace(B.DIFICULTADES[i], **{campo: valor})
        return True

    def mover(self, i: int, p: Parametro, sentido: int) -> bool:
        """Un paso hacia arriba o hacia abajo, sin salir de lo permitido."""
        actual, tipo = self.valor(i, p.campo), _TIPOS[p.campo]
        if tipo is bool:
            return self.poner(i, p.campo, not actual)
        nuevo = max(p.minimo, min(p.maximo, round(actual + sentido * p.paso, 4)))
        return self.poner(i, p.campo, int(nuevo) if tipo is int or float(nuevo).is_integer() else nuevo)

    def cambiado(self, i: int, campo: str) -> bool:
        return self.valor(i, campo) != getattr(self.iniciales[i], campo)

    def restaurar(self, i: int, campo: str) -> bool:
        return self.poner(i, campo, getattr(self.iniciales[i], campo))

    def guardar(self) -> str:
        """Escribe los cambios en parametros.py. Devuelve qué salió mal, o nada."""
        cambios = {
            (nueva.nombre, c): getattr(nueva, c)
            for nueva, vieja in zip(B.DIFICULTADES, self._escritas) for c in _TIPOS if getattr(nueva, c) != getattr(vieja, c)
        }
        if not cambios:
            return ""
        temporal = self.archivo.with_suffix(".nuevo")
        try:
            with open(self.archivo, encoding="utf-8", newline="") as f:
                texto = escribir_valores(f.read(), cambios)
            # Antes de reemplazar el archivo se comprueba que lo nuevo se puede leer.
            prueba: dict = {}
            exec(compile(texto, str(self.archivo), "exec"), prueba)
            B.leer_dificultades(prueba["DIFICULTADES"])
            with open(temporal, "w", encoding="utf-8", newline="") as f:
                f.write(texto)
            os.replace(temporal, self.archivo)
        except (OSError, ValueError, SyntaxError, KeyError, SystemExit):
            return "No se pudo guardar en parametros.py: los cambios valen solo hasta cerrar el juego."
        self._escritas = list(B.DIFICULTADES)
        return ""
