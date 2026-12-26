"""Dibuja la jornada: cámara, mapa, entidades e interfaz."""

import math

import pygame

from . import balance as B
from .arte import bacterias, boris, escenario, laboratorio, objetos
from .arte import paleta as P
from .arte.fuente import escribir
from .nucleo.boris import ETAPAS, etapa
from .nucleo.contaminacion import NOMBRE_ESTADO, estado_de, mostrar
from .nucleo.emparejamiento import compartimento_para
from .nucleo.jugador import Jugador
from .nucleo.mapa import ALTO, ANCHO, MUEBLES, T, Mapa
from .nucleo.medicina import NIVELES, QUIMICOS, RECETAS, nombre_de
from .nucleo.modelo import LADOS
from .nucleo.mundo import Mundo, Objeto, Opcion
from .vista_menus import casilla_marcada, dosis

W, H = B.LIENZO
BOTON_USAR = pygame.Rect(W // 2 - 130, H - 28, 290, 22)
BOTON_LIMPIAR = pygame.Rect(W // 2 - 130, H - 56, 290, 22)
BOTON_DORMIR = pygame.Rect(210, 8, 284, 22)
# Tareas que caben en el panel: el resto se ve con Tab.
RENGLONES = 5
ADELANTO = 0.32
CASILLA = 24


def casilla(i: int, espacios: int) -> pygame.Rect:
    """Lugar de cada espacio del inventario: dos columnas sobre el panel del lente."""
    filas = (espacios + 1) // 2
    return pygame.Rect(8 + (i % 2) * (CASILLA + 2), H - 74 - (filas - i // 2) * (CASILLA + 2), CASILLA, CASILLA)


SUSTO = 90


class VistaJornada:
    def __init__(self, mapa: Mapa) -> None:
        self.mapa = mapa
        self.suelo = escenario.pintar(mapa).convert()
        self.x = self.y = 0.0
        self.sala = None
        self.reloj_sala = 0.0
        base = escenario.minimapa_base(mapa)
        self.minimapa = base.get_rect(topright=(W - 6, 6))
        # Cartel con el nombre del jefe y la pista para esquivarlo.
        self.aviso_jefe, self.reloj_jefe = None, 0.0
        # Aviso de que aún no se puede dormir, y nivel que muestra la botella: sube de a poco al recoger.
        self.reloj_pendiente = 0.0
        self.nivel = 0.0
        # Lo que les pasa a los demás jugadores.
        self.noticia, self.reloj_noticia = "", 0.0

    def contar(self, texto: str) -> None:
        self.noticia, self.reloj_noticia = texto, 3.5

    @staticmethod
    def _foco(m: Mundo):
        """A quién sigue la cámara: si uno quedó fuera hasta mañana, a un compañero."""
        en_pie = m.partida.en_pie()
        return en_pie[0] if m.activo.estado == "fuera" and en_pie else m.activo

    def avisar_pendiente(self) -> None:
        self.reloj_pendiente = 1.5

    def _meta(self, m: Mundo) -> tuple[float, float]:
        """La cámara se adelanta un poco hacia donde se mueve el jugador."""
        j = self._foco(m)
        x = max(0.0, min(ANCHO - W, j.x + j.vx * ADELANTO - W / 2))
        return x, max(0.0, min(ALTO - H, j.y + j.vy * ADELANTO - H / 2))

    def centrar(self, m: Mundo) -> None:
        self.x, self.y = self._meta(m)
        self.sala, self.aviso_jefe = None, None
        self.reloj_pendiente, self.reloj_noticia, self.nivel = 0.0, 0.0, m.partida.frasco

    def actualizar(self, m: Mundo, dt: float) -> None:
        mx, my = self._meta(m)
        k = 1 - math.exp(-5 * dt)
        self.x += (mx - self.x) * k
        self.y += (my - self.y) * k
        self.reloj_noticia -= dt
        sala = self.mapa.sala_en(m.x, m.y)
        if sala and sala != self.sala:
            self.sala, self.reloj_sala = sala, 2.2
        self.reloj_sala -= dt
        self.reloj_jefe -= dt
        self.reloj_pendiente -= dt
        self.nivel += (m.partida.frasco - self.nivel) * k

    def dibujar(self, s, m: Mundo, efectos, t: float, opcion: Opcion | None, interfaz: bool = True, sueno: float = 0.0, seguido: int | None = None) -> None:
        cam = [round(self.x), round(self.y)]
        if efectos.sacudida > 0:
            cam[0] += round(3 * math.sin(t * 78))
            cam[1] += round(3 * math.cos(t * 95))
        s.fill(P.VACIO)
        s.blit(self.suelo, (-cam[0], -cam[1]))
        vista = pygame.Rect(cam[0] - 90, cam[1] - 120, W + 180, H + 220)
        for c in m.charcos:
            bacterias.charco(s, c, cam, t)
        self._monumentos(s, m, cam, vista, t)
        for o in m.ondas:
            bacterias.onda(s, o, cam)

        # Lo que está más abajo tapa a lo que está más arriba.
        cosas = [(e.y, e) for e in m.enemigos if vista.collidepoint(e.x, e.y)] + [(j.y, j) for j in m.partida.jugadores if j.estado != "fuera" and vista.collidepoint(j.x, j.y)] + [(o.y, o) for o in m.objetos if vista.collidepoint(o.x, o.y)]
        cosas += [(laboratorio.profundidad(tipo), tipo) for tipo, q in MUEBLES.items() if q.ancho and vista.collidepoint(q.x, q.y)]
        if vista.collidepoint(m.boris.x, m.boris.y):
            cosas.append((m.boris.y, m.boris))
        for _, e in sorted(cosas, key=lambda c: c[0]):
            if isinstance(e, Objeto):
                objetos.objeto(s, e.tipo, round(e.x) - cam[0], round(e.y) - cam[1], t)
            elif isinstance(e, str):
                laboratorio.mueble(s, e, cam, t, m.boris.usa == e, m.partida.mesa, m.boris.trabaja, m.partida.cofre)
            elif e is m.boris:
                self._boris(s, m, cam, t)
            elif isinstance(e, Jugador):
                self._gotita(s, m, e, cam, t)
            else:
                bacterias.dibujar(s, e, cam, t, (m.x, m.y))
                self._heridas(s, m, e, cam)
        if vista.collidepoint(m.boris.x, m.boris.y):
            self._rotulo_boris(s, m, cam)
        for b in m.balas:
            objetos.bala(s, round(b.x) - cam[0], round(b.y) - cam[1], b.vx, b.vy, b.de)
        for g in m.gotas:
            bacterias.gota(s, g, cam)
        for g in m.escupitajos:
            bacterias.escupitajo(s, g, cam)
        s.blit(escenario.penumbra(), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        efectos.dibujar(s, cam)
        if interfaz:
            self._interfaz(s, m, t, opcion, sueno, seguido)

    @staticmethod
    def _heridas(s, m: Mundo, e, cam) -> None:
        """Lo que le queda a un microbio ya herido."""
        if not e.heridas:
            return
        dif, jefe = m.partida.dificultad, e.tipo in B.JEFES
        total = dif.disparos_para_jefe if jefe else dif.disparos_para_matar
        r = pygame.Rect(0, 0, 44 if jefe else 24, 4)
        r.center = round(e.x) - cam[0], round(e.y - e.altura - B.DEFS[e.tipo].radio) - cam[1] - 12
        pygame.draw.rect(s, P.NEGRO, r.inflate(2, 2))
        pygame.draw.rect(s, P.BLANCO, r)
        pygame.draw.rect(s, P.ROJO, (r.x, r.y, math.ceil(r.w * max(0, 1 - e.heridas / total)), r.h))

    def _gotita(self, s, m: Mundo, j: Jugador, cam, t: float) -> None:
        x, y, mia = round(j.x) - cam[0], round(j.y) - cam[1], j is m.activo
        if j.estado == "caida":
            total = m.partida.dificultad.segundos_para_revivir or 1
            objetos.caida(s, x, y, t, j.numero, j.reloj / total, j.avance)
            escenario.rotulo(s, f"{j.nombre}: {math.ceil(j.reloj)} s", x, y - 28, P.ROJO)
            return
        visible = j.inmunidad <= 0 or int(t * 18) % 2 == 0
        asustado = any(e.alerta and math.hypot(e.x - j.x, e.y - j.y) < SUSTO for e in m.enemigos)
        objetos.jugador(s, x, y, j.vx, j.vy, j.mano, t + j.numero, visible, asustado, j.numero)
        if mia and j.estamina < 1:
            self._estamina(s, m, pygame.Rect(x - 14, y + 18, 28, 3), t)
        elif not mia:
            escenario.rotulo(s, j.nombre, x, y + 20, P.TINTA[0])

    @staticmethod
    def _boris(s, m: Mundo, cam, t: float) -> None:
        b, mesa = m.boris, m.partida.mesa
        lleva = None
        if b.trabaja and b.anda:
            # Primero lleva un químico; después de destilar, el resultado.
            paso = etapa(mesa.falta, m.partida.dificultad.segundos_mezcla)
            lleva = (None, RECETAS[mesa.encargo].quimicos[0], RECETAS[mesa.encargo].quimicos[1], mesa.encargo)[paso]
        boris.en_el_mapa(s, round(b.x) - cam[0], round(b.y) - cam[1], t, b.mira, b.anda, b.usa is not None, lleva)

    @staticmethod
    def _rotulo_boris(s, m: Mundo, cam) -> None:
        """Lo que dice; si no, lo que está preparando, con su avance, o su nombre."""
        b, mesa = m.boris, m.partida.mesa
        x, y = round(b.x) - cam[0], round(b.y) - cam[1] - 38
        total = m.partida.dificultad.segundos_mezcla
        if b.trabaja:
            r = pygame.Rect(x - 18, y - 2, 36, 4)
            pygame.draw.rect(s, P.NEGRO, r.inflate(2, 2))
            pygame.draw.rect(s, P.BLANCO, r)
            pygame.draw.rect(s, P.JADE[1], (r.x, r.y, round(r.w * (1 - mesa.falta / total)), r.h))
            y -= 6
        if b.dice:
            boris.bocadillo(s, b.dice, x, y)
        else:
            escenario.rotulo(s, ETAPAS[etapa(mesa.falta, total)][1] if b.trabaja else "Boris", x, y - 4, P.AZUL)

    def _monumentos(self, s, m: Mundo, cam, vista, t) -> None:
        for i, (ojos, altar) in enumerate(zip(self.mapa.ojos, self.mapa.estuches)):
            persona = m.partida.personas[i] if i < len(m.partida.personas) else None
            if vista.colliderect((ojos.x - 95, ojos.y, 190, 180)):
                presente = persona is not None and persona.presente
                if persona:
                    dx, dy = m.x - ojos.x, m.y - ojos.y - 66
                    d = max(1.0, math.hypot(dx, dy))
                    k = min(1.0, d / 90)
                    mirada = dict.fromkeys(LADOS, (dx / d * 5 * k, dy / d * 2 * k))
                    lentes = {lado: persona.ojos[lado].lente for lado in LADOS}
                    escenario.persona_en_espejo(s, ojos, cam, persona.cara, mirada, lentes, t, persona.enfermedad)
                if persona:
                    x, y = ojos.frente[0] - cam[0], ojos.frente[1] - cam[1]
                    accion = {"puesto": "guardar sus lentes", "espera": "espera sus lentes", "guardado": "aún no llama", "ausente": "aún no llama"}[persona.estado]
                    accion = "hoy sin lentes" if persona.enfermedad else "¡gracias!" if persona.hecho else accion
                    escenario.rotulo(s, f"{persona.nombre}: {accion}", x, y + 8, P.AZUL if presente else P.TINTA[1])
                    e = persona.enfermedad
                    if e:
                        escenario.rotulo(s, f"{e.datos.nombre}: {NIVELES[e.nivel - 1].lower()}", x, y + 20, P.ROJO)
                        escenario.rotulo(s, f"Necesita {dosis(e.dosis)} de {nombre_de(e.remedio).lower()}", x, y + 31, P.TINTA[0])
                if presente:
                    for lado in LADOS:
                        escenario.rotulo(s, f"Ojo {lado}", ojos.hueco(lado)[0] - cam[0] + (-22 if lado == "derecho" else 22), y - 8)
            if vista.colliderect((altar.x - 80, altar.y - 20, 160, 110)):
                x, y = round(altar.x) - cam[0], round(altar.y) - cam[1]
                if persona is None:
                    escenario.rotulo(s, "Sin dueño", x, y + 24, P.TINTA[2])
                    continue
                objetos.estuche(s, x - altar.separacion, x + altar.separacion, y + 24, persona, t)
                for lado, letra in (("izquierdo", "I"), ("derecho", "D")):
                    escribir(s, letra, altar.hueco(lado)[0] - cam[0], y + 74, P.AZUL, 2, P.BLANCO)
                estado = estado_de(persona.contaminacion)
                escenario.rotulo(s, persona.nombre, x, y - 24)
                escenario.rotulo(s, f"{mostrar(persona.contaminacion)}/100 {NOMBRE_ESTADO[estado]}", x, y - 12, P.ESTADO[estado])

    def _interfaz(self, s, m: Mundo, t: float, opcion: Opcion | None, sueno: float, seguido: int | None) -> None:
        p = m.partida
        # Un renglón por tarea pendiente, primero lo urgente.
        pendientes = sorted(p.tareas(), key=lambda tarea: (tarea.accion != "curar", tarea.persona.puesto))
        renglones = pendientes if len(pendientes) <= RENGLONES else pendientes[:RENGLONES - 1]
        mas = len(pendientes) - len(renglones)
        panel = pygame.Surface((196, 58 + 11 * max(1, len(renglones) + bool(mas))), pygame.SRCALPHA)
        panel.fill((*P.BLANCO, 215))
        s.blit(panel, (6, 6))
        escribir(s, f"Día {p.dia}", 12, 18, P.AZUL, 2, P.BLANCO, "izquierda")
        escribir(s, f"{p.puntos} pts  x{p.racha:.2f}".replace(".", ","), 196, 13, P.TINTA[0], 1, P.BLANCO, "derecha")
        agenda = p.agenda()
        escribir(s, f"Tareas {sum(tarea.hecha for tarea in agenda)}/{len(agenda) + p.pedidos}", 196, 24, P.AZUL, 1, P.BLANCO, "derecha")
        # Vida de la gotita.
        poca = p.vida <= B.VIDA_AVISO
        if not poca or int(t * 4) % 2:
            objetos.corazon(s, 19, 36, 1)
        pygame.draw.rect(s, P.NEGRO, (29, 31, 126, 10))
        pygame.draw.rect(s, P.LOZA[2], (30, 32, 124, 8))
        pygame.draw.rect(s, P.ROJO if poca else P.ROSA[1], (30, 32, math.ceil(124 * p.vida / B.VIDA_MAX), 8))
        for i in range(1, 5):
            pygame.draw.line(s, P.NEGRO, (30 + i * 25, 32), (30 + i * 25, 34))
        escribir(s, f"{math.ceil(p.vida)}/{B.VIDA_MAX}", 196, 36, P.ROJO if poca else P.TINTA[0], 1, P.BLANCO, "derecha")
        # Estamina.
        pygame.draw.polygon(s, P.NARANJA, [(20, 43), (15, 49), (18, 49), (17, 54), (23, 47), (19, 47)])
        self._estamina(s, m, pygame.Rect(30, 45, 124, 6), t)
        escribir(s, "Shift", 196, 48, P.ROJO if m.agotada else P.TINTA[0], 1, P.BLANCO, "derecha")
        for i, tarea in enumerate(renglones):
            y, q, e = 63 + i * 11, tarea.persona, tarea.persona.enfermedad
            curar = tarea.accion == "curar" and e
            casilla_marcada(s, 17, y, False)
            escribir(s, f"{q.nombre}: {tarea.accion}", 27, y, P.ROJO if curar else P.TINTA[0], 1, P.BLANCO, "izquierda")
            if curar:
                escribir(s, NIVELES[e.nivel - 1], 196, y, P.ROJO, 1, P.BLANCO, "derecha")
        if mas:
            escribir(s, f"y {mas} más (Tab)", 27, 63 + len(renglones) * 11, P.TINTA[1], 1, P.BLANCO, "izquierda")
        if not renglones:
            escribir(s, "Ya viene otro paciente..." if p.pedidos else "Tareas completas", 12, 63, P.AZUL, 1, P.BLANCO, "izquierda")

        self._inventario(s, m)
        self._minimapa(s, m, t, seguido)
        self._companeros(s, m, t)
        self._flechas_caidas(s, m, (self.x, self.y))
        # Botella de la esquina: se llena con cada frasco recogido.
        capacidad = p.dificultad.capacidad_solucion
        objetos.frasco(s, W - 40, H - 10, self.nivel / capacidad, t, 2)
        for i in range(1, 4):
            pygame.draw.line(s, P.TINTA[1], (W - 24, H - 12 - i * 19), (W - 17, H - 12 - i * 19))
        llena = p.frasco >= capacidad
        escribir(s, "¡Llena!" if llena else "Solución", W - 40, H - 134, P.AZUL, 1, P.BLANCO)
        escribir(s, f"{mostrar(p.frasco)}/{capacidad:g} ml", W - 40, H - 123, P.AZUL, 1, P.BLANCO)

        if p.mano:
            fondo = pygame.Surface((150, 62), pygame.SRCALPHA)
            fondo.fill((*P.BLANCO, 215))
            s.blit(fondo, (6, H - 68))
            s.blit(objetos.disco(min(10, math.ceil(p.mano.contaminacion / B.LENTE_LIMITE * 10))), (11, H - 62))
            escribir(s, f"Ojo {p.mano.ojo}", 48, H - 56, P.TINTA[0], 1, P.BLANCO, "izquierda")
            receta = str(p.mano.receta)
            escribir(s, receta, 48 if len(receta) < 7 else 12, H - 39 if len(receta) < 7 else H - 28, P.AZUL, 2 if len(receta) < 7 else 1, P.BLANCO, "izquierda")
            pygame.draw.rect(s, P.NEGRO, (11, H - 18, 106, 9))
            pygame.draw.rect(s, P.LOZA[2], (12, H - 17, 104, 7))
            parte = p.mano.contaminacion / B.LENTE_LIMITE
            estado = P.ESTADO[estado_de(parte * 100)]
            pygame.draw.rect(s, estado, (12, H - 17, round(104 * min(1.0, parte)), 7))
            # Desde esta marca la infección es segura.
            pygame.draw.line(s, P.ROJO, (12 + round(1.04 * p.dificultad.umbral_infeccion), H - 21), (12 + round(1.04 * p.dificultad.umbral_infeccion), H - 9))
            escribir(s, f"{mostrar(p.mano.contaminacion)}/{B.LENTE_LIMITE}", 137, H - 14, estado, 1, P.BLANCO)

        if p.mano and p.mano.contaminacion >= B.LENTE_AVISO and int(t * 4) % 2:
            escribir(s, "¡Lente a punto de perderse!", W // 2, 262, P.ROJO, 2, P.BLANCO)
        limpieza = m.limpieza()
        if limpieza:
            texto, util = limpieza
            self._boton(s, BOTON_LIMPIAR, texto, P.TINTA[0] if util else P.ROJO)
        if p.puede_terminar() and m.activo.en_pie:
            texto = "Mantén (T): dormir. ¡Todo listo!"
            if p.por_votos:
                votos = p.votantes()
                pide = "Esperando a los demás" if m.activo.listo else "(T) dormir"
                texto = f"{pide} · {sum(j.listo for j in votos)}/{len(votos)}"
            self._boton(s, BOTON_DORMIR, texto, P.TINTA[0], sueno)
        elif self.reloj_pendiente > 0:
            n = len(p.tareas()) + p.pedidos
            texto = f"Para dormir {'falta 1 tarea' if n == 1 else f'faltan {n} tareas'}" if n else f"Revive a {p.caidas()[0].nombre} o espera" if p.caidas() else "Guarda el lente antes de dormir" if p.mano else "Un compañero lleva un lente"
            self._boton(s, BOTON_DORMIR, texto, P.ROJO)
        if self.aviso_jefe and self.reloj_jefe > 0:
            d = B.JEFES[self.aviso_jefe]
            fondo = pygame.Surface((284, 36), pygame.SRCALPHA)
            fondo.fill((*P.BLANCO, 225))
            s.blit(fondo, (BOTON_DORMIR.x, 36))
            escribir(s, f"¡{d.nombre}!", BOTON_DORMIR.centerx, 47, P.ROJO, 2, P.BLANCO)
            escribir(s, d.ataque, BOTON_DORMIR.centerx, 63, P.TINTA[0], 1, P.BLANCO)
        if self.reloj_noticia > 0:
            escribir(s, self.noticia, W // 2, 116, P.NARANJA, 2, P.BLANCO)
        if not m.activo.en_pie:
            caida = m.activo.estado == "caida"
            texto = f"Caíste: {math.ceil(m.activo.reloj)} s" if caida else "Te secaste"
            if m.activo.avance:
                texto = "¡Te están reviviendo!"
            escribir(s, texto, W // 2, 92, P.ROJO, 3, P.BLANCO)
            escribir(s, "Un compañero puede revivirte si llega a tu lado" if caida else "Tu equipo puede traerte con una vida, desde el cofre del laboratorio", W // 2, H - 18, P.TINTA[0], 1, P.BLANCO)
        elif opcion and opcion.accion == "revivir":
            self._boton(s, BOTON_USAR, f"Mantén (E): {opcion.texto}", avance=opcion.amigo.avance)
        elif opcion:
            self._boton(s, BOTON_USAR, f"(E) {opcion.texto}")
        elif p.dia == 1:
            texto = f"Lleva el lente a su estuche: lado {'I' if compartimento_para(p.mano.ojo) == 'izquierdo' else 'D'}" if p.mano else "Ve a un ojo que espera y pulsa E. Apunta con el mouse y dispara con clic o espacio"
            escribir(s, texto, W // 2, H - 18, P.TINTA[0], 1, P.BLANCO)
        if self.reloj_sala > 0 and self.sala and self.sala.nombre:
            escribir(s, self.sala.nombre, W // 2, H - 72, P.AZUL, 2, P.BLANCO)

    @staticmethod
    def _companeros(s, m: Mundo, t: float) -> None:
        """Nombre y vida de los demás, o cuánto les queda para que los revivan."""
        for i, j in enumerate(j for j in m.partida.jugadores if j is not m.activo):
            y = 112 + i * 11
            pygame.draw.circle(s, P.NEGRO, (W - 126, y), 4)
            pygame.draw.circle(s, objetos.COLOR_JUGADOR[j.numero][0], (W - 126, y), 3)
            escribir(s, j.nombre, W - 118, y, P.TINTA[0], 1, P.BLANCO, "izquierda")
            if j.en_pie:
                pygame.draw.rect(s, P.NEGRO, (W - 53, y - 3, 46, 7))
                pygame.draw.rect(s, P.LOZA[2], (W - 52, y - 2, 44, 5))
                pygame.draw.rect(s, P.ROSA[1], (W - 52, y - 2, math.ceil(44 * j.vida / B.VIDA_MAX), 5))
            elif j.estado == "fuera" or int(t * 4) % 2:
                escribir(s, "fuera" if j.estado == "fuera" else f"¡Cayó! {math.ceil(j.reloj)} s", W - 7, y, P.ROJO, 1, P.BLANCO, "derecha")

    @staticmethod
    def _flechas_caidas(s, m: Mundo, cam) -> None:
        """En el borde de la pantalla, hacia dónde está cada gotita que hay que revivir."""
        if not m.activo.en_pie:
            return
        for j in m.partida.jugadores:
            x, y = j.x - cam[0], j.y - cam[1]
            if j.estado != "caida" or (0 < x < W and 0 < y < H):
                continue
            a = math.atan2(y - H / 2, x - W / 2)
            k = min((W / 2 - 150) / max(1e-6, abs(math.cos(a))), (H / 2 - 60) / max(1e-6, abs(math.sin(a))))
            px, py = W / 2 + math.cos(a) * k, H / 2 + math.sin(a) * k
            for largo, color in ((15, P.NEGRO), (11, objetos.COLOR_JUGADOR[j.numero][0])):
                pygame.draw.polygon(s, color, [(px + math.cos(a + d) * largo, py + math.sin(a + d) * largo) for d in (0, 2.5, -2.5)])
            escribir(s, f"{math.ceil(j.reloj)} s", px, py + 18, P.ROJO, 1, P.BLANCO)

    def _inventario(self, s, m: Mundo) -> None:
        inv = m.partida.inventario
        pilas = inv.pilas()
        for i in range(inv.espacios):
            r = casilla(i, inv.espacios)
            elegida = i == inv.elegido and i < len(pilas)
            pygame.draw.rect(s, P.NEGRO, r.inflate(2, 2), border_radius=3)
            pygame.draw.rect(s, P.CELESTE[1] if elegida else P.LOZA[4], r, border_radius=2)
            if i < len(pilas):
                objetos.item(s, pilas[i][0], *r.center)
                if pilas[i][1] > 1:
                    escribir(s, str(pilas[i][1]), r.right - 4, r.bottom - 4, P.ROJO, 1, P.BLANCO)
                if elegida:
                    pygame.draw.rect(s, P.DORADO[1], r, 2, border_radius=2)
            escribir(s, str(i + 1), r.x + 4, r.y + 4, P.TINTA[1], 1, P.BLANCO)
        item = inv.actual()
        if item:
            r = casilla(0, inv.espacios)
            x, y = r.x + 2 * CASILLA + 8, casilla(inv.elegido, inv.espacios).centery
            c = m.companero_cerca()
            escribir(s, nombre_de(item), x, y - 9, P.AZUL, 1, P.BLANCO, "izquierda")
            escribir(s, "Mézclalo en la mesa" if item in QUIMICOS else "(R) usar", x, y + 1, P.TINTA[0], 1, P.BLANCO, "izquierda")
            escribir(s, f"(G) dar a {c.nombre}" if c else "(G) soltar", x, y + 11, P.TINTA[0], 1, P.BLANCO, "izquierda")

    @staticmethod
    def _estamina(s, m: Mundo, r: pygame.Rect, t: float) -> None:
        """Barra de estamina. Parpadea en rojo mientras está agotada."""
        pygame.draw.rect(s, P.NEGRO, r.inflate(2, 2))
        pygame.draw.rect(s, P.LOZA[2], r)
        color = P.DORADO[1] if not m.agotada else P.ROJO if int(t * 6) % 2 else P.ROSA[2]
        pygame.draw.rect(s, color, (r.x, r.y, math.ceil(r.w * m.estamina), r.h))

    @staticmethod
    def _boton(s, r: pygame.Rect, texto: str, color=P.TINTA[0], avance: float = 0.0) -> None:
        pygame.draw.rect(s, P.NEGRO, r.inflate(4, 4))
        pygame.draw.rect(s, P.CELESTE[2], r)
        pygame.draw.rect(s, P.CELESTE[1], (r.x, r.y, round(r.w * min(1.0, avance)), r.h))
        pygame.draw.rect(s, P.BLANCO, r, 1)
        escribir(s, texto, *r.center, color, 1, P.BLANCO)

    def _minimapa(self, s, m: Mundo, t: float, seguido: int | None = None) -> None:
        base = escenario.minimapa_base(self.mapa)
        ox, oy = W - base.get_width() - 6, 6
        s.blit(base, (ox, oy))

        def punto(x, y, color, tam=3):
            px, py = ox + 2 + round(x / T), oy + 2 + round(y / T)
            s.fill(P.NEGRO, (px - tam // 2 - 1, py - tam // 2 - 1, tam + 2, tam + 2))
            s.fill(color, (px - tam // 2, py - tam // 2, tam, tam))

        # Solo quienes tienen algo pendiente: los demás se ven en el mapa grande.
        for tarea in m.partida.tareas():
            q = tarea.persona
            ojos, altar = self.mapa.ojos[q.puesto], self.mapa.estuches[q.puesto]
            if tarea.accion == "curar":
                punto(ojos.x, ojos.y + 60, P.VERDE[3 + int(t * 4) % 2], 5)
                continue
            punto(altar.x, altar.y + 24, P.ESTADO[estado_de(q.contaminacion)], 3)
            if int(t * 3) % 3:
                punto(ojos.x, ojos.y + 60, P.NARANJA, 3)
        if seguido is not None:
            # El que se eligió en el mapa grande.
            for x, y in (self.mapa.ojos[seguido].frente, self.mapa.estuches[seguido].frente):
                pygame.draw.circle(s, P.ROJO, (ox + 2 + round(x / T), oy + 2 + round(y / T)), 6, 1)
        for o in m.objetos:
            punto(o.x, o.y, P.ROSA[1] if o.tipo in ("vida", "mucina") else P.MORADO[1], 2)
        punto(m.boris.x, m.boris.y, P.JADE[1], 5)
        for j in (j for j in m.partida.jugadores if j is not m.activo and j.estado != "fuera"):
            if j.estado == "caida" and int(t * 6) % 2:
                punto(j.x, j.y, P.ROJO, 7)
            punto(j.x, j.y, objetos.COLOR_JUGADOR[j.numero][1], 3)
        punto(m.x, m.y, P.BLANCO, 3)
        for e in m.enemigos:
            if e.tipo in B.JEFES and int(t * 6) % 3:
                punto(e.x, e.y, P.ROJO, 6)
