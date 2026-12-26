"""Menús: fichas (tareas, pacientes, enfermedades, recetas y microbios) y mesa de trabajo."""

import math
from collections import Counter
from functools import lru_cache

import pygame

from . import balance as B
from .arte import bacterias, boris, objetos, sintomas
from .arte import paleta as P
from .arte.caras import imagen
from .arte.fuente import escribir, partir
from .nucleo.contaminacion import estado_de, mostrar
from .nucleo.enemigos import Enemigo
from .nucleo.medicina import BOTIN, ENFERMEDADES, MEZCLA, MEZCLA_MINIMA, NIVELES, QUIMICOS, RECETAS, nombre_de, quien_suelta

W, H = B.LIENZO
PAGINAS = ("Tareas", "Pacientes", "Enfermedades", "Recetas", "Microbios")
PAGINA_RECETAS = 3
PESTANAS = [pygame.Rect(14 + i * 100, 8, 95, 20) for i in range(len(PAGINAS))]
CERRAR = pygame.Rect(W - 104, 8, 90, 20)
COLOR_NIVEL = (P.OLIVA, P.NARANJA, P.ROJO, (122, 16, 60))
ESTADOS = {"puesto": "Pide guardar lentes", "espera": "Pide sus lentes", "guardado": "Lentes en el estuche", "ausente": "Usa sus lentes"}


def fondo(s) -> None:
    s.fill(P.AZULEJO[3])
    for x in range(0, W, 32):
        pygame.draw.line(s, P.AZULEJO[4], (x, 0), (x, H))
    for y in range(0, H, 32):
        pygame.draw.line(s, P.AZULEJO[4], (0, y), (W, y))


def caja(s, r: pygame.Rect, color=P.BLANCO, borde=P.NEGRO) -> None:
    pygame.draw.rect(s, borde, r.inflate(2, 2), border_radius=4)
    pygame.draw.rect(s, color, r, border_radius=3)


def _texto(s, texto, x, y, color=P.TINTA[0], escala=1) -> None:
    escribir(s, texto, x, y, color, escala, P.BLANCO, "izquierda")


def _ingredientes(s, receta: str, tengo: Counter, derecha: int, y: int) -> None:
    """Cada químico de la receta, alineados a la derecha y apagados si faltan."""
    quedan, quimicos = tengo.copy(), RECETAS[receta].quimicos
    for i, q in enumerate(quimicos):
        x, hay = derecha - 34 * (len(quimicos) - i) + 17, quedan[q] > 0
        quedan[q] -= 1
        objetos.item(s, q, x, y, apagado=not hay)
        escribir(s, QUIMICOS[q].sigla, x, y + 16, P.AZUL if hay else P.ROJO, 1, P.BLANCO)


def casilla_marcada(s, x: int, y: int, marcada: bool) -> None:
    """Cuadrito de una tarea, con su visto si está hecha. (x, y) es el centro."""
    r = pygame.Rect(x - 4, y - 4, 9, 9)
    pygame.draw.rect(s, P.NEGRO, r.inflate(2, 2))
    pygame.draw.rect(s, P.JADE[1] if marcada else P.BLANCO, r)
    if marcada:
        pygame.draw.lines(s, P.BLANCO, False, [(x - 2, y), (x - 1, y + 2), (x + 3, y - 2)], 2)


def dosis(n: int) -> str:
    return "1 dosis" if n == 1 else f"{n} dosis"


def quienes(quimico: str, jefes: bool = True) -> str:
    """Microbios que sueltan un químico, con los jefes al final."""
    return ", ".join(B.DEFS[m].nombre for m in quien_suelta(quimico) if jefes or m in B.MICROBIOS) if quimico != "mucina" else "Todos los microbios"


# --- Fichas (Tab): páginas que se deslizan ---

# Zona que se desliza y su barra.
ZONA = pygame.Rect(0, 34, W - 16, H - 50)
RIEL = pygame.Rect(W - 13, 36, 8, H - 54)


class Hoja:
    """Página más larga que la pantalla: apila cajas y solo dibuja las que se ven."""

    def __init__(self, s, desliza: float) -> None:
        self.s, self.desliza, self.alto = s, round(desliza), 0

    def caja(self, alto: int, color=P.BLANCO) -> pygame.Rect | None:
        r = pygame.Rect(14, ZONA.y + 2 + self.alto - self.desliza, ZONA.w - 24, alto)
        self.alto += alto + 5
        if not r.colliderect(ZONA):
            return None
        caja(self.s, r, color)
        return r

    def titulo(self, texto: str, color=P.AZUL) -> None:
        y = ZONA.y + 9 + self.alto - self.desliza
        self.alto += 18
        if ZONA.y - 10 < y < ZONA.bottom + 10:
            _texto(self.s, texto, 16, y, color)


def fichas(s: pygame.Surface, partida, t: float, pagina: int, desde_mesa: bool = False, desliza: float = 0.0) -> float:
    """Dibuja la página y devuelve cuánto se puede deslizar."""
    fondo(s)
    # Químicos y medicamentos a mano: el estante, la mezcla y el inventario propio.
    tengo = partida.mesa.estante + Counter(partida.inventario.items) + Counter(partida.mesa.mezcla)
    hoja = Hoja(s, desliza)
    s.set_clip(ZONA)
    (_tareas, _pacientes, _enfermedades, _recetas, _microbios)[pagina](hoja, partida, tengo, t)
    s.set_clip(None)
    for i, (r, nombre) in enumerate(zip(PESTANAS, PAGINAS)):
        caja(s, r, P.CELESTE[1] if i == pagina else P.CELESTE[3])
        escribir(s, nombre, *r.center, P.TINTA[0], 1, P.BLANCO)
    caja(s, CERRAR, P.CELESTE[3])
    escribir(s, "(Esc) a la mesa" if desde_mesa else "(Esc) cerrar", *CERRAR.center, P.TINTA[0], 1, P.BLANCO)
    tope = max(0.0, hoja.alto - ZONA.h + 4)
    if tope:
        pygame.draw.rect(s, P.NEGRO, RIEL.inflate(2, 2), border_radius=4)
        pygame.draw.rect(s, P.LOZA[3], RIEL, border_radius=3)
        pygame.draw.rect(s, P.CELESTE[0], barra(desliza, tope), border_radius=3)
    pie = "En la vida real, un ojo rojo o con dolor es urgente: quítate los lentes y ve al especialista." if pagina in (1, 2) else "Tab o flechas: cambiar de página  ·  Rueda, W y S, o la barra: deslizar" if pagina != 3 else "Es un juego: las recetas simplifican fórmulas reales. No prepares nada en casa."
    escribir(s, pie, W // 2, H - 7, P.TINTA[1], 1, P.BLANCO)
    return tope


def barra(desliza: float, tope: float) -> pygame.Rect:
    """Parte de la barra que se arrastra."""
    alto = max(24, round(RIEL.h * ZONA.h / (ZONA.h + tope)))
    return pygame.Rect(RIEL.x, RIEL.y + round((RIEL.h - alto) * min(1.0, desliza / tope)), RIEL.w, alto)


def desliza_en(y: float, tope: float) -> float:
    """Cuánto hay que deslizar para que la barra quede centrada en `y`."""
    alto = barra(0, tope).h
    return max(0.0, min(tope, (y - RIEL.y - alto / 2) / (RIEL.h - alto) * tope))


def _tareas(h: Hoja, partida, tengo: Counter, t: float) -> None:
    s, agenda = h.s, partida.agenda()
    hechas, total = sum(x.hecha for x in agenda), len(agenda) + partida.pedidos
    r = h.caja(34, P.CELESTE[3])
    if r:
        _texto(s, f"Día {partida.dia}: {hechas} de {total} tareas", r.x + 10, r.y + 12, escala=2)
        _texto(s, "Hay que completarlas todas para poder dormir", r.x + 10, r.y + 26, P.TINTA[1])
        zona = pygame.Rect(r.right - 210, r.y + 11, 200, 12)
        pygame.draw.rect(s, P.NEGRO, zona.inflate(2, 2))
        pygame.draw.rect(s, P.BLANCO, zona)
        pygame.draw.rect(s, P.JADE[1], (zona.x, zona.y, round(zona.w * hechas / max(1, total)), zona.h))
    # Primero lo que falta, y de eso lo urgente.
    for tarea in sorted(agenda, key=lambda x: (x.hecha, x.accion != "curar", x.persona.puesto)):
        p, e = tarea.persona, tarea.persona.enfermedad
        r = h.caja(30, P.JADE[3] if tarea.hecha else (255, 238, 232) if tarea.accion == "curar" else P.BLANCO)
        if not r:
            continue
        casilla_marcada(s, r.x + 14, r.centery, tarea.hecha)
        if tarea.accion == "curar":
            titulo = f"Curar a {p.nombre}"
            detalle = f"{e.datos.nombre} {NIVELES[e.nivel - 1].lower()}: {dosis(e.dosis)} de {nombre_de(e.remedio).lower()}" if e else "Ya está sano"
        elif tarea.accion == "guardar":
            titulo, detalle = f"Guardar los lentes de {p.nombre}", "De sus ojos a su estuche"
        else:
            titulo, detalle = f"Devolver los lentes a {p.nombre}", "De su estuche a sus ojos"
        _texto(s, titulo, r.x + 30, r.y + 10)
        _texto(s, detalle, r.x + 30, r.y + 21, P.TINTA[1])
        escribir(s, "Completada" if tarea.hecha else "Pendiente", r.right - 10, r.y + 10, P.JADE[0] if tarea.hecha else P.NARANJA, 1, P.BLANCO, "derecha")
    if partida.pedidos:
        r = h.caja(20, P.LOZA[3])
        if r:
            _texto(s, f"{'Falta 1 paciente' if partida.pedidos == 1 else f'Faltan {partida.pedidos} pacientes'} por llamar hoy: {'su tarea aparecerá' if partida.pedidos == 1 else 'sus tareas aparecerán'} aquí", r.x + 30, r.centery, P.TINTA[1])
    if partida.mano:
        r = h.caja(20)
        if r:
            _texto(s, f"Llevas un lente del ojo {partida.mano.ojo} ({partida.mano.receta}): déjalo en su lugar", r.x + 30, r.centery, P.NARANJA)


def _pacientes(h: Hoja, partida, tengo: Counter, t: float) -> None:
    s, acciones = h.s, {id(tarea.persona): tarea for tarea in partida.agenda()}
    # Los enfermos y los que piden algo van primero.
    orden = sorted(partida.personas, key=lambda p: (p.enfermedad is None, id(p) not in acciones or acciones[id(p)].hecha, p.puesto))
    for p in orden:
        e, r = p.enfermedad, h.caja(52, (255, 238, 232) if p.enfermedad else P.BLANCO)
        if not r:
            continue
        # Los ojos del espejo son transparentes: la foto usa la cara con ojos cerrados.
        foto = sintomas.espejo(p.cara, e.tipo, e.nivel, True) if e else imagen(f"espejo_{p.cara}_cerrado")
        s.blit(pygame.transform.scale(foto, (52, 48)), (r.x + 2, r.y + 2))
        _texto(s, p.nombre, r.x + 62, r.y + 11, escala=2)
        _texto(s, "Hoy no puede usar lentes" if e else ESTADOS[p.estado], r.x + 62, r.y + 27, P.ROJO if e else P.TINTA[1])
        limpieza = estado_de(p.contaminacion)
        _texto(s, f"Estuche: {mostrar(p.contaminacion)}/100", r.x + 62, r.y + 40, P.ESTADO[limpieza])
        tarea = acciones.get(id(p))
        if tarea:
            casilla_marcada(s, r.x + 172, r.y + 40, tarea.hecha)
            _texto(s, tarea.accion.capitalize(), r.x + 182, r.y + 40, P.TINTA[1] if tarea.hecha else P.NARANJA)
        x = r.x + 250
        if not e:
            _texto(s, "Ojos sanos", x, r.y + 11, P.AZUL)
            _texto(s, "Su lugar está en el mapa (M)", x, r.y + 27, P.TINTA[1])
            continue
        _texto(s, e.datos.nombre, x, r.y + 9)
        _texto(s, NIVELES[e.nivel - 1], x, r.y + 21, COLOR_NIVEL[e.nivel - 1])
        for k in range(len(NIVELES)):
            pygame.draw.rect(s, P.NEGRO, (x + 56 + k * 13, r.y + 17, 12, 8))
            pygame.draw.rect(s, COLOR_NIVEL[k] if k < e.nivel else P.LOZA[2], (x + 57 + k * 13, r.y + 18, 10, 6))
        _texto(s, f"{dosis(e.dosis).capitalize()} · tienes {tengo[e.remedio]}", x, r.y + 44, P.AZUL if tengo[e.remedio] >= e.dosis else P.TINTA[1])
        _ingredientes(s, e.remedio, tengo, r.right - 6, r.y + 28)
        escribir(s, nombre_de(e.remedio), r.right - 8, r.y + 8, P.TINTA[0], 1, P.BLANCO, "derecha")


def _enfermedades(h: Hoja, partida, tengo: Counter, t: float) -> None:
    s, dif = h.s, partida.dificultad
    r = h.caja(44, P.CELESTE[3])
    if r:
        _texto(s, f"Quien duerme con un lente en {dif.umbral_infeccion:g} % o más amanece infectado: mientras más sucio, más grave.", r.x + 10, r.y + 10)
        _texto(s, f"Con menos puede salvarse: el riesgo crece hasta {dif.probabilidad_infeccion * 100:.0f} % y siempre es leve. Lava los lentes en un lavamanos.", r.x + 10, r.y + 22)
        _texto(s, "Leve y moderada: colirio normal. Grave y crítica: colirio fuerte, con cinco químicos.", r.x + 10, r.y + 34)
    for k, (clave, e) in enumerate(ENFERMEDADES.items()):
        r = h.caja(196)
        if not r:
            continue
        _texto(s, e.nombre, r.x + 10, r.y + 13, escala=2)
        enfermos = [p.nombre for p in partida.personas if p.enfermedad and p.enfermedad.tipo == clave]
        escribir(s, f"Hoy: {', '.join(enfermos)}" if enfermos else "Hoy nadie la tiene", r.right - 10, r.y + 13, P.ROJO if enfermos else P.TINTA[1], 1, P.BLANCO, "derecha")
        _texto(s, e.que_es, r.x + 10, r.y + 30)
        _texto(s, f"Causa: {e.origen[0].lower()}{e.origen[1:]}", r.x + 10, r.y + 42, P.NARANJA)
        cara = (B.PERSONAS[k % len(B.PERSONAS)], B.PERROS[k % 4], B.GATOS[k % 4])[k % 3]
        for n in range(1, 5):
            x = r.x + 10 + (n - 1) * 146
            s.blit(pygame.transform.scale(sintomas.espejo(cara, clave, n, True), (48, 44)), (x, r.y + 52))
            _texto(s, NIVELES[n - 1], x + 53, r.y + 59, COLOR_NIVEL[n - 1])
            for j, linea in enumerate(partir(e.sintomas[n - 1], 88)[:3]):
                _texto(s, linea, x + 53, r.y + 70 + j * 10, P.TINTA[1])
            _texto(s, f"Cura: {dosis(partida.dosis(clave, n))}", x, r.y + 104, P.AZUL)
        for j, receta in enumerate((e.remedio, e.remedio + "_f")):
            y = r.y + 128 + j * 40
            pygame.draw.line(s, P.LOZA[2], (r.x + 8, y - 14), (r.right - 8, y - 14))
            objetos.item(s, receta, r.x + 22, y + 4)
            _texto(s, RECETAS[receta].nombre, r.x + 40, y - 4)
            _texto(s, "Leve y moderada" if j == 0 else "Grave y crítica (sirve para todas)", r.x + 40, y + 8, P.TINTA[1])
            _ingredientes(s, receta, tengo, r.right - 6, y)
    h.titulo("Quién suelta cada químico: página Recetas o Microbios", P.TINTA[1])


def _recetas(h: Hoja, partida, tengo: Counter, t: float) -> None:
    s = h.s
    h.titulo("Recetas: júntalas en la mesa del laboratorio y Boris las prepara")
    for clave, receta in RECETAS.items():
        r = h.caja(36)
        if not r:
            continue
        objetos.item(s, clave, r.x + 20, r.y + 18)
        _texto(s, receta.nombre + (f"  ·  tienes {tengo[clave]}" if tengo[clave] else ""), r.x + 40, r.y + 12)
        _texto(s, f"Hoy {'quedan' if partida.quedan_soluciones() != 1 else 'queda'} {partida.quedan_soluciones()} por preparar, de {partida.ml_de_hoy():.0f} ml: rinde más con más pacientes" if clave == "solucion" else receta.uso, r.x + 40, r.y + 24, P.TINTA[1])
        _ingredientes(s, clave, tengo, r.right - 6, r.y + 13)
    h.titulo("Químicos: cada uno lo sueltan ciertos microbios al morir")
    for clave, q in QUIMICOS.items():
        r = h.caja(32)
        if not r:
            continue
        objetos.item(s, clave, r.x + 20, r.y + 16)
        _texto(s, f"{q.nombre} ({q.sigla})", r.x + 40, r.y + 10)
        _texto(s, q.funcion, r.x + 40, r.y + 22, P.TINTA[1])
        escribir(s, f"Tienes {tengo[clave]}", r.right - 10, r.y + 10, P.AZUL if tengo[clave] else P.ROJO, 1, P.BLANCO, "derecha")
        escribir(s, quienes(clave), r.right - 10, r.y + 22, P.NARANJA, 1, P.BLANCO, "derecha")


@lru_cache(maxsize=1)
def _muestras() -> dict:
    """Un ejemplar quieto de cada microbio, para retratarlo."""
    lista = {}
    for tipo in B.DEFS:
        e = Enemigo(tipo, 0.0, 0.0, (0.0, 0.0), estado="normal")
        e.cuerpo = [[-11.0 * (i + 1), 5 * math.sin(i)] for i in range(5 if tipo == "estreptococo" else 3)] if tipo in ("estreptococo", "serpiente") else []
        lista[tipo] = e
    return lista


def _microbios(h: Hoja, partida, tengo: Counter, t: float) -> None:
    s, dif, faltan = h.s, partida.dificultad, partida.faltantes()
    for tipo, d in B.DEFS.items():
        jefe = tipo in B.JEFES
        if tipo == next(iter(B.MICROBIOS)):
            h.titulo("Microbios: además de sus químicos, a veces dejan mucina")
        elif tipo == next(iter(B.JEFES)):
            h.titulo(f"Jefes: sueltan {dif.quimicos_por_jefe} químicos y {dif.mucinas_por_jefe} mucinas cada uno")
        r = h.caja(96 if tipo == "superfago" else 66 if jefe else 56, P.BLANCO)
        if not r:
            continue
        e = _muestras()[tipo]
        suelo = r.bottom - 20 if tipo in ("superfago", "bacteriofago") else r.centery
        bacterias.dibujar(s, e, (-(r.x + (62 if e.cuerpo else 46)), -suelo), t, (0, 0))
        _texto(s, d.nombre, r.x + 100, r.y + 12, escala=2)
        _texto(s, d.ataque, r.x + 100, r.y + 28, P.TINTA[1])
        aguanta = dif.disparos_para_jefe if jefe else dif.disparos_para_matar
        _texto(s, f"Aguanta {aguanta} disparos" + ("" if jefe else f"  ·  Aparece desde el día {d.desde_dia}, o antes si hace falta"), r.x + 100, r.y + 42, P.TINTA[1])
        for i, q in enumerate(BOTIN[tipo]):
            x = r.right - 24 - (len(BOTIN[tipo]) - 1 - i) * 36
            objetos.item(s, q, x, r.y + 20)
            escribir(s, QUIMICOS[q].sigla, x, r.y + 37, P.AZUL, 1, P.BLANCO)
            if faltan[q] > 0:
                escribir(s, "¡Falta!", x, r.y + 48, P.ROJO, 1, P.BLANCO)


def _hueco(s, r: pygame.Rect, clave: str | None, raton, n: int | None = None, color=P.LOZA[4]) -> None:
    """Espacio de la mesa, con su químico, sigla y cantidad."""
    encima = r.collidepoint(raton)
    caja(s, r, P.CELESTE[2] if encima else color, P.DORADO[1] if encima and clave else P.NEGRO)
    if clave is None:
        return
    objetos.item(s, clave, r.centerx, r.y + 17, apagado=n == 0)
    sigla = QUIMICOS[clave].sigla if clave in QUIMICOS else "LISTO"
    escribir(s, sigla, r.centerx, r.bottom - 6, P.TINTA[0] if n != 0 else P.TINTA[2], 1, P.BLANCO)
    if n:
        escribir(s, str(n), r.right - 5, r.y + 7, P.ROJO, 1, P.BLANCO)


def _botonera(s, r: pygame.Rect, texto: str, raton, activo: bool = True) -> None:
    caja(s, r, (P.CELESTE[1] if r.collidepoint(raton) else P.CELESTE[2]) if activo else P.LOZA[3])
    escribir(s, texto, *r.center, P.TINTA[0] if activo else P.TINTA[2], 1, P.BLANCO)


def casillas_inventario(espacios: int) -> list[pygame.Rect]:
    return [pygame.Rect(232 + i * 50, 146, 44, 42) for i in range(espacios)]


CASILLAS_MEZCLA = [pygame.Rect(232 + i * 47, 52, 40, 42) for i in range(MEZCLA)]
CASILLA_LISTO = pygame.Rect(568, 48, 56, 50)
CASILLAS_ESTANTE = {q: pygame.Rect(229 + i * 37, 224, 34, 42) for i, q in enumerate(QUIMICOS)}
# Zonas donde se puede soltar lo que se arrastra.
ZONAS = {"mezcla": pygame.Rect(228, 36, 238, 72), "inventario": pygame.Rect(228, 128, 408, 66), "estante": pygame.Rect(228, 206, 408, 66)}
BOTON_MEZCLAR = pygame.Rect(472, 62, 68, 22)
BOTON_GUARDAR = pygame.Rect(516, 129, 116, 14)
BOTON_RECETARIO = pygame.Rect(232, 8, 130, 18)
SALUDO = "Trae los químicos que sueltan los microbios y mézclalos aquí. Las fórmulas están en el recetario."
FALLO = "Eso no es ninguna receta, pero no gastaste nada. Compara con el recetario (Tab)."


def origen_en(pos, partida):
    """Qué químico hay bajo el mouse: (zona, posición o clave, químico)."""
    pilas = partida.inventario.pilas()
    for i, r in enumerate(casillas_inventario(partida.inventario.espacios)):
        if r.collidepoint(pos) and i < len(pilas):
            return "inventario", i, pilas[i][0]
    for i, r in enumerate(CASILLAS_MEZCLA):
        if r.collidepoint(pos) and i < len(partida.mesa.mezcla):
            return "mezcla", i, partida.mesa.mezcla[i]
    for q, r in CASILLAS_ESTANTE.items():
        if r.collidepoint(pos) and partida.mesa.estante[q] > 0:
            return "estante", q, q
    return None


def mesa(s: pygame.Surface, partida, t: float, raton, dicho: str, arrastre) -> None:
    """Mesa de trabajo: el jugador arma la mezcla guiándose por el recetario. El mundo sigue andando."""
    m, inv = partida.mesa, partida.inventario
    fondo(s)
    foto = pygame.Rect(8, 8, boris.ANCHO * 2, boris.ALTO * 2)
    caja(s, foto)
    s.blit(boris.retrato((t * 0.31) % 1 < 0.05, m.encargo is not None and int(t * 6) % 2 == 0), foto)

    _botonera(s, BOTON_RECETARIO, "(Tab) Ver recetario", raton)
    _botonera(s, CERRAR, "(Esc) salir", raton)
    escribir(s, "Mezcla: de 3 a 5 químicos", 232, 42, P.AZUL, 1, P.BLANCO, "izquierda")
    for i, r in enumerate(CASILLAS_MEZCLA):
        _hueco(s, r, m.mezcla[i] if i < len(m.mezcla) else None, raton)
        if i:
            escribir(s, "+", r.x - 4, r.centery, P.TINTA[0], 2, P.BLANCO)
    _botonera(s, BOTON_MEZCLAR, "(E) Mezclar", raton, len(m.mezcla) >= MEZCLA_MINIMA and not m.encargo)
    escribir(s, ">", 554, 73, P.TINTA[0], 2, P.BLANCO)
    escribir(s, "Listo", CASILLA_LISTO.centerx, 42, P.AZUL, 1, P.BLANCO)
    _hueco(s, CASILLA_LISTO, m.encargo if m.listo else None, raton, color=P.JADE[3] if m.listo else P.LOZA[4])
    if m.encargo and not m.listo:
        total = partida.dificultad.segundos_mezcla or 1
        pygame.draw.rect(s, P.JADE[1], (CASILLA_LISTO.x + 4, CASILLA_LISTO.bottom - 10, round((CASILLA_LISTO.w - 8) * (1 - m.falta / total)), 6))
        for i in range(5):
            k = (t * 1.4 + i * 0.23) % 1
            pygame.draw.circle(s, P.JADE[1 + i % 2], (CASILLA_LISTO.x + 10 + i * 9, CASILLA_LISTO.y + 36 - round(k * 28)), 4 - round(k * 3))

    pilas = inv.pilas()
    escribir(s, f"Tu inventario {len(pilas)}/{inv.espacios}", 232, 136, P.AZUL, 1, P.BLANCO, "izquierda")
    _botonera(s, BOTON_GUARDAR, "(G) Guardar todo", raton, any(i in QUIMICOS for i in inv.items))
    for i, r in enumerate(casillas_inventario(inv.espacios)):
        _hueco(s, r, pilas[i][0] if i < len(pilas) else None, raton, pilas[i][1] if i < len(pilas) else None)
        escribir(s, str(i + 1), r.x + 5, r.y + 6, P.TINTA[1], 1, P.BLANCO)
    escribir(s, "Estante compartido", 232, 214, P.AZUL, 1, P.BLANCO, "izquierda")
    for q, r in CASILLAS_ESTANTE.items():
        _hueco(s, r, q, raton, m.estante[q])
    # Ayuda, o la descripción del químico bajo el mouse.
    ayuda, fijado = "Clic o arrastrar: mover  ·  1 a 8: poner en la mezcla  ·  Q: vaciarla", origen_en(raton, partida)
    if fijado and not arrastre:
        clave = fijado[2]
        ayuda = f"{QUIMICOS[clave].nombre}. Lo suelta: {quienes(clave, False)}" if clave in QUIMICOS else f"{RECETAS[clave].nombre}: {RECETAS[clave].uso.lower()}"
    escribir(s, ayuda, 432, 282, P.AZUL if fijado else P.TINTA[1], 1, P.BLANCO)

    # Cuadro de diálogo.
    r = pygame.Rect(8, 300, W - 16, 52)
    for extra, color in ((3, (16, 22, 44)), (2, (150, 182, 220)), (0, (52, 74, 118)), (-3, (18, 24, 48))):
        pygame.draw.rect(s, color, r.inflate(extra * 2, extra * 2), border_radius=4)
    escribir(s, "Boris:", 22, 318, (160, 200, 240), 2, None, "izquierda")
    for i, linea in enumerate(partir(dicho, 500, 2 if len(partir(dicho, 500, 2)) <= 2 else 1)):
        escribir(s, linea, 100, 318 + i * 19, (232, 240, 250), 2 if len(partir(dicho, 500, 2)) <= 2 else 1, None, "izquierda")
    if int(t * 2) % 2:
        pygame.draw.polygon(s, (190, 214, 240), [(616, 336), (622, 340), (616, 344)])
    if arrastre:
        objetos.item(s, arrastre[2], *raton)
