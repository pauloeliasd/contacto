"""Jugador automático para pruebas: sigue la ruta más corta, con o sin esquivar."""

import math
from collections import Counter

from juego import balance as B
from juego.nucleo.emparejamiento import rechazo
from juego.nucleo.mapa import MESA_FRENTE
from juego.nucleo.medicina import BOTIN, RECETAS
from juego.nucleo.modelo import LADOS


class Piloto:
    def __init__(self, mundo, esquiva: bool) -> None:
        self.m, self.esquiva = mundo, esquiva
        self.ruta: list = []
        self.meta = None
        self.receta = self.caza = self.fija = None
        # Si no avanza en un rato, pasa de largo unos segundos sin esquivar.
        self.t = self.sin_esquivar = 0.0
        self.marca = (0.0, mundo.x, mundo.y)

    def _objetivo(self):
        """(monumento, persona, hueco) al que ir ahora."""
        p, mapa = self.m.partida, self.m.mapa
        if p.mano:
            destinos = [
                (mapa.ojos[q.puesto] if h.tipo == "ojo" else mapa.estuches[q.puesto], q, h)
                for q in p.personas
                for h in ([*q.ojos.values()] if q.estado == "espera" else []) + [*q.estuche.values()]
                if rechazo(p.mano, h) is None
            ]
            # Prefiere ojos que esperan antes que devolverlo a un estuche.
            return next((d for d in destinos if d[2].tipo == "ojo"), destinos[0])
        for t in sorted((t for t in p.tareas() if t.accion != "curar"), key=lambda t: t.accion):
            if t.accion == "guardar":
                for lado in LADOS:
                    if t.persona.ojos[lado].lente:
                        return mapa.ojos[t.persona.puesto], t.persona, t.persona.ojos[lado]
            else:
                for h in t.persona.ojos.values():
                    if h.lente:
                        continue
                    for q in p.personas:
                        for c in q.estuche.values():
                            if c.lente and rechazo(c.lente, h) is None:
                                return mapa.estuches[q.puesto], q, c
        raise AssertionError("Tarea imposible: no hay un lente válido")

    def _provision(self):
        """Mucina más cercana, si hace falta preparar una vida."""
        m, p = self.m, self.m.partida
        if p.mano or p.vida >= 70 or not p.inventario.cabe("mucina") or p.inventario.items.count("mucina") >= 3 or p.mesa.encargo:
            return None
        return min((o for o in m.objetos if o.tipo == "mucina"), key=lambda o: math.dist((o.x, o.y), (m.x, m.y)), default=None)

    def _botica(self):
        """Lugar al que ir para preparar o entregar medicamentos y solución. None si no hay nada que hacer."""
        m, p, inv = self.m, self.m.partida, self.m.partida.inventario
        self.caza = None
        if p.mano:
            return None
        for q in p.personas:
            if q.enfermedad and q.enfermedad.en(inv.items):
                return m.mapa.ojos[q.puesto].frente
        quiere = [q.enfermedad.remedio for q in p.personas if q.enfermedad]
        if p.quedan_soluciones() and p.frasco < min(60, p.dificultad.capacidad_solucion):
            quiere.append("solucion")
        if p.vida < 70 and Counter(inv.items)["mucina"] + p.mesa.estante["mucina"] >= 3:
            quiere.insert(0, "vida")
        if p.mesa.encargo:
            return MESA_FRENTE
        for receta in quiere:
            falta = Counter(RECETAS[receta].quimicos) - p.mesa.estante - Counter(inv.items)
            if not falta:
                self.receta = receta
                return MESA_FRENTE
            en_mapa = Counter(o.tipo for o in m.objetos)
            if not falta - en_mapa:
                if len(inv.pilas()) >= inv.espacios:
                    self.receta = None
                    return MESA_FRENTE
                o = min((o for o in m.objetos if o.tipo in falta), key=lambda o: math.dist((o.x, o.y), (m.x, m.y)))
                return o.x, o.y
            # Lo que falta se consigue cazando a quien lo suelta. Para la solución no se aparta de su camino.
            if receta != "solucion" or not p.tareas():
                cercano = lambda o: math.dist((o.x, o.y), (m.x, m.y))  # noqa: E731
                suelto = min((o for o in m.objetos if o.tipo in falta and inv.cabe(o.tipo)), key=cercano, default=None)
                # No cambia de presa a mitad de camino.
                presa = self.fija if self.fija in m.enemigos and any(q in falta for q in BOTIN[self.fija.tipo]) else None
                presa = presa or min((e for e in m.enemigos if e.altura < 8 and any(q in falta for q in BOTIN[e.tipo])), key=cercano, default=None)
                self.caza = self.fija = presa
                if suelto or presa:
                    return (suelto or presa).x, (suelto or presa).y
        return None

    def _atender_botica(self) -> bool:
        """Usa lo que se puede usar aquí mismo. Devuelve si hizo algo."""
        m, p = self.m, self.m.partida
        inv = p.inventario
        if "solucion" in inv.items and p.frasco < p.dificultad.capacidad_solucion:
            inv.elegido = [i for i, _ in inv.pilas()].index("solucion")
            m.usar_item()
            return True
        if "vida" in inv.items and p.vida < 80:
            inv.elegido = [i for i, _ in inv.pilas()].index("vida")
            m.usar_item()
            return True
        o = m.opcion()
        if o and o.accion in ("curar", "recoger"):
            m.usar(o)
            return True
        if o and o.accion == "mesa" and not p.mesa.encargo:
            if p.mesa.guardar_todo(inv):
                return True
            p.mesa.vaciar(inv)
            if not self.receta or Counter(RECETAS[self.receta].quimicos) - p.mesa.estante:
                return False
            for q in RECETAS[self.receta].quimicos:
                p.mesa.mover(inv, "estante", q, "mezcla")
            return m.mezclar() is not None
        return False

    def _estuche_sucio(self):
        p = self.m.partida
        sucios = [q for q in p.personas if q.contaminacion >= 15]
        if p.mano or p.tareas() or p.frasco < 1 or not sucios:
            return None
        return max(sucios, key=lambda q: q.contaminacion)

    def terminado(self) -> bool:
        p = self.m.partida
        return p.puede_terminar() and not self._provision() and not self._botica() and not self._estuche_sucio()

    def _disparar(self) -> None:
        m = self.m
        blancos = [e for e in m.enemigos if math.dist((e.x, e.y), (m.x, m.y)) < 200 and e.altura < 8]
        m.activo.dispara = self.esquiva and bool(blancos) and not m.partida.mano
        if m.activo.dispara:
            e = min(blancos, key=lambda e: math.dist((e.x, e.y), (m.x, m.y)))
            m.activo.apunta = math.atan2(e.y - m.y, e.x - m.x)
        self.quieto = m.activo.dispara and self.caza is not None and math.dist((self.caza.x, self.caza.y), (m.x, m.y)) < 150 and m.mapa.visible(m.x, m.y, self.caza.x, self.caza.y)

    def paso(self) -> None:
        m, p = self.m, self.m.partida
        self.t += B.PASO
        self._disparar()
        if self.t - self.marca[0] > 3:
            if math.dist((m.x, m.y), self.marca[1:]) < 60:
                self.sin_esquivar = self.t + 1.5
                self.meta = None
            self.marca = (self.t, m.x, m.y)
        if self._atender_botica():
            return
        # Limpia al pasar por un lavamanos: el lente que lleva, o el estuche si está sucio.
        limpieza = m.limpieza()
        if limpieza and limpieza[1] and (p.mano or m._dueno().contaminacion >= 15):
            m.limpiar(B.PASO)
            m.direccion = (0.0, 0.0)
            return
        objeto, botica, sucio, hueco = self._provision(), self._botica(), self._estuche_sucio(), None
        if objeto:
            x, y = objeto.x, objeto.y
        elif botica:
            x, y = botica
        elif sucio:
            x, y = m.mapa.estuches[sucio.puesto].frente
        elif not p.mano and not p.tareas():
            # Espera el próximo pedido.
            m.direccion = (0.0, 0.0)
            return
        else:
            monumento, _, hueco = self._objetivo()
            x, y = monumento.hueco(hueco.lado)
        if self.quieto and self.caza and botica:
            # A tiro: le dispara sin acercarse más, moviéndose de lado.
            a = math.atan2(self.caza.y - m.y, self.caza.x - m.x) + math.pi / 2 * (1 if int(self.t * 1.5) % 2 else -1)
            m.direccion = (math.cos(a), math.sin(a))
            return
        if self.meta is None or math.dist(self.meta, (x, y)) > (0 if hueco else 40) or not self.ruta:
            self.meta, self.ruta = (x, y), m.mapa.camino((m.x, m.y), (x, y))[1:] + [(x, y)]
        if hueco and math.hypot(m.x - x, m.y - y) < 14:
            o = m.opcion()
            assert o and o.hueco is hueco, (o, hueco)
            m.usar(o)
            self.ruta = []
            return
        while len(self.ruta) > 1 and math.dist((m.x, m.y), self.ruta[0]) < 16:
            self.ruta.pop(0)
        dx, dy = self.ruta[0][0] - m.x, self.ruta[0][1] - m.y
        d = math.hypot(dx, dy) or 1
        dx, dy = dx / d, dy / d
        if self.esquiva and not m.a_salvo and self.t > self.sin_esquivar:
            peligros = [(q[0], q[1], 75) for e in m.enemigos if e.peligroso for q in [(e.x, e.y), *([] if e.tipo in B.JEFES else e.cuerpo)]]
            peligros += [(g.x, g.y, 45) for g in m.gotas] + [(c.x, c.y, 50) for c in m.charcos]
            for e in m.enemigos:
                # A la ameba se la encierra encarándola un instante.
                if e.tipo == "ameba" and e.estado == "normal" and e.descanso <= 0 and math.dist((m.x, m.y), (e.x, e.y)) < 110:
                    m.direccion = ((e.x - m.x) / 100, (e.y - m.y) / 100)
                    return
            for px, py, alcance in peligros:
                d = math.hypot(m.x - px, m.y - py)
                if 0 < d < alcance:
                    fuerza = 1.6 * (1 - d / alcance)
                    # Aparta y rodea, para no quedarse trabado de frente.
                    ax, ay = (m.x - px) / d, (m.y - py) / d
                    dx += (ax - ay * 0.6) * fuerza
                    dy += (ay + ax * 0.6) * fuerza
            if math.dist((m.x, m.y), self.ruta[0]) > 90:
                self.ruta = []
        bx, by = m.boris.x - m.x, m.boris.y - m.y
        if math.hypot(bx, by) < 30 and bx * dx + by * dy > 0:
            # Boris se detiene a conversar: lo rodea.
            dx, dy = dx - by / 15, dy + bx / 15
        m.direccion = (dx, dy)
        m.correr = self.esquiva and any(e.tipo in B.JEFES and math.dist((m.x, m.y), (e.x, e.y)) < 200 for e in m.enemigos)


def jugar_dia(mundo, esquiva: bool, limite: float = 1500) -> float:
    piloto, t = Piloto(mundo, esquiva), 0.0
    p = mundo.partida
    while p.fase == "jornada" and t < limite and not piloto.terminado():
        piloto.paso()
        if p.fase == "jornada":
            mundo.avanzar(B.PASO)
        mundo.sacar_eventos()
        t += B.PASO
    return t
