import { APARICION, CONTAMINACION, DESTINO, LENTE, MICROBIOS, SIMULACION } from '../config/balance.ts';
import type { Azar } from './azar.ts';
import { estucheTrasGuardar, limitar, mostrar, perdido } from './contaminacion.ts';
import { rechazoAlGuardar, type Rechazo } from './emparejamiento.ts';
import {
  crearMicrobio, maximoMicrobios, microbiosIniciales, moverMicrobio, rebotarDesde, tiposDelDia, type Microbio,
} from './microbios.ts';
import type { Partida } from './partida.ts';
import type { Compartimento, Lado, Lente, Punto, Rect } from './tipos.ts';

export interface LenteEnCampo {
  lente: Lente;
  estado: 'reposo' | 'arrastrado' | 'regresando' | 'guardado';
  x: number;
  y: number;
  origen: Punto;
  /** Punto desde el que empezó a regresar, y avance de 0 a 1. */
  desde: Punto;
  avance: number;
  inmunidad: number;
}

export interface DestinoEnCampo { compartimento: Compartimento; x: number; y: number }

export type Evento =
  | { tipo: 'toque'; x: number; y: number; dano: number }
  | { tipo: 'rechazo'; x: number; y: number; causa: Rechazo }
  | { tipo: 'guardado'; x: number; y: number }
  | { tipo: 'completa' }
  | { tipo: 'derrota' };

export interface Geometria {
  zona: Rect;
  ojos: Record<Lado, Punto>;
  compartimentos: Record<Lado, Punto>;
}

/** Distancia de un punto al segmento a-b: detecta toques aunque el lente vaya rápido. */
export function distanciaASegmento(px: number, py: number, ax: number, ay: number, bx: number, by: number): number {
  const dx = bx - ax;
  const dy = by - ay;
  const largo2 = dx * dx + dy * dy;
  const t = largo2 === 0 ? 0 : Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / largo2));
  return Math.hypot(px - (ax + dx * t), py - (ay + dy * t));
}

/** La acción de una noche: arrastre, microbios y colisiones. No conoce Phaser. */
export class Campo {
  readonly lentes: LenteEnCampo[];
  readonly destinos: DestinoEnCampo[];
  readonly microbios: Microbio[];
  readonly puntero: Punto = { x: 0, y: 0 };
  arrastrado: LenteEnCampo | null = null;
  terminado = false;

  private readonly partida: Partida;
  private readonly zona: Rect;
  private readonly azar: Azar;
  private readonly prohibidos: Punto[];
  private readonly radioLente = LENTE.radioVisual * LENTE.factorColision;
  private eventos: Evento[] = [];
  private pendientes: number;
  private relojExtra: number = APARICION.cadaExtra;
  private sobrante = 0;

  constructor(partida: Partida, geometria: Geometria) {
    this.partida = partida;
    this.azar = partida.azar;
    this.zona = geometria.zona;
    this.lentes = partida.lentes.map((lente) => {
      const o = geometria.ojos[lente.ojo];
      return {
        lente, estado: 'reposo', x: o.x, y: o.y, origen: { ...o }, desde: { ...o }, avance: 0, inmunidad: 0,
      };
    });
    this.destinos = Object.values(partida.estuche.compartimentos).map((compartimento) => ({
      compartimento, ...geometria.compartimentos[compartimento.lado],
    }));
    this.prohibidos = [...Object.values(geometria.ojos), ...Object.values(geometria.compartimentos)];
    this.microbios = Array.from({ length: maximoMicrobios(partida.dia) }, crearMicrobio);
    this.pendientes = microbiosIniciales(partida.dia);
  }

  /** Toma el lente más cercano al punto. También sirve para atraparlo mientras regresa. */
  tomar(x: number, y: number): boolean {
    if (this.terminado || this.arrastrado) return false;
    let mejor: LenteEnCampo | null = null;
    let menor: number = LENTE.radioAgarre;
    for (const l of this.lentes) {
      if (l.estado === 'guardado') continue;
      const d = Math.hypot(l.x - x, l.y - y);
      if (d <= menor) {
        menor = d;
        mejor = l;
      }
    }
    if (!mejor) return false;
    mejor.estado = 'arrastrado';
    this.arrastrado = mejor;
    this.apuntar(x, y);
    return true;
  }

  apuntar(x: number, y: number): void {
    this.puntero.x = x;
    this.puntero.y = y;
  }

  soltar(): void {
    const l = this.arrastrado;
    if (!l) return;
    this.arrastrado = null;
    const destino = this.destinoCercano(l.x, l.y);
    if (!destino) {
      this.regresar(l);
      return;
    }
    const causa = rechazoAlGuardar(l.lente, destino.compartimento);
    if (causa) {
      l.lente.contaminacion = limitar(l.lente.contaminacion + CONTAMINACION.errorDestino);
      this.eventos.push({ tipo: 'rechazo', x: destino.x, y: destino.y, causa });
      this.regresar(l);
      return;
    }
    this.guardar(l, destino);
  }

  /** Avanza la simulación en pasos fijos, sin importar los cuadros por segundo. */
  avanzar(dt: number): void {
    this.sobrante += Math.min(dt, SIMULACION.maxPorCuadro);
    while (this.sobrante >= SIMULACION.paso && !this.terminado) {
      this.sobrante -= SIMULACION.paso;
      this.paso(SIMULACION.paso);
    }
  }

  sacarEventos(): Evento[] {
    const e = this.eventos;
    if (e.length > 0) this.eventos = [];
    return e;
  }

  /** Destino a cuyo imán llega un punto, el más cercano si hay varios. */
  destinoCercano(x: number, y: number): DestinoEnCampo | null {
    let mejor: DestinoEnCampo | null = null;
    let menor: number = DESTINO.radio + DESTINO.alcanceIman;
    for (const d of this.destinos) {
      const distancia = Math.hypot(d.x - x, d.y - y);
      if (distancia <= menor) {
        menor = distancia;
        mejor = d;
      }
    }
    return mejor;
  }

  /** Comprueba la derrota: también la usa el modo de depuración al cambiar la contaminación. */
  comprobarDerrota(causa: string): boolean {
    if (this.terminado || !perdido(this.partida.estuche)) return false;
    this.terminado = true;
    this.partida.perder(causa);
    this.eventos.push({ tipo: 'derrota' });
    return true;
  }

  private guardar(l: LenteEnCampo, destino: DestinoEnCampo): void {
    const { estuche } = this.partida;
    const antes = estuche.contaminacion;
    l.estado = 'guardado';
    l.x = destino.x;
    l.y = destino.y;
    destino.compartimento.lente = l.lente;
    estuche.contaminacion = estucheTrasGuardar(antes, l.lente.contaminacion);
    this.eventos.push({ tipo: 'guardado', x: destino.x, y: destino.y });
    const traia = mostrar(l.lente.contaminacion);
    if (this.comprobarDerrota(`Tenía ${mostrar(antes)} y guardaste un lente con ${traia} de contaminación.`)) return;
    if (this.lentes.every((otro) => otro.estado === 'guardado')) {
      this.terminado = true;
      this.eventos.push({ tipo: 'completa' });
    }
  }

  private regresar(l: LenteEnCampo): void {
    l.estado = 'regresando';
    l.desde.x = l.x;
    l.desde.y = l.y;
    l.avance = 0;
  }

  private paso(dt: number): void {
    this.aparecer(dt);
    for (const m of this.microbios) {
      if (m.estado === 'activo') moverMicrobio(m, dt, this.zona, this.azar);
    }
    for (const l of this.lentes) {
      l.inmunidad = Math.max(0, l.inmunidad - dt);
      if (l.estado !== 'arrastrado' && l.estado !== 'regresando') continue;
      const x = l.x;
      const y = l.y;
      if (l.estado === 'arrastrado') this.seguir(l, dt);
      else this.flotar(l, dt);
      this.colisionar(l, x, y);
    }
  }

  private seguir(l: LenteEnCampo, dt: number): void {
    let { x, y } = this.puntero;
    const destino = this.destinoCercano(x, y);
    if (destino) {
      const alcance = DESTINO.radio + DESTINO.alcanceIman;
      const cercania = 1 - Math.hypot(destino.x - x, destino.y - y) / alcance;
      const tiron = DESTINO.fuerzaIman * cercania;
      x += (destino.x - x) * tiron;
      y += (destino.y - y) * tiron;
    }
    const factor = 1 - Math.exp(-LENTE.seguimiento * dt);
    let dx = (x - l.x) * factor;
    let dy = (y - l.y) * factor;
    const largo = Math.hypot(dx, dy);
    const maximo = LENTE.velocidadMax * dt;
    if (largo > maximo) {
      dx *= maximo / largo;
      dy *= maximo / largo;
    }
    l.x += dx;
    l.y += dy;
  }

  private flotar(l: LenteEnCampo, dt: number): void {
    l.avance = Math.min(1, l.avance + dt / LENTE.tiempoRegreso);
    const suave = l.avance * l.avance * (3 - 2 * l.avance);
    l.x = l.desde.x + (l.origen.x - l.desde.x) * suave;
    l.y = l.desde.y + (l.origen.y - l.desde.y) * suave;
    if (l.avance >= 1) l.estado = 'reposo';
  }

  private colisionar(l: LenteEnCampo, desdeX: number, desdeY: number): void {
    if (l.inmunidad > 0) return;
    for (const m of this.microbios) {
      if (m.estado !== 'activo') continue;
      const def = MICROBIOS[m.tipo];
      if (distanciaASegmento(m.x, m.y, desdeX, desdeY, l.x, l.y) >= this.radioLente + def.radio) continue;
      l.lente.contaminacion = limitar(l.lente.contaminacion + def.dano);
      l.inmunidad = LENTE.inmunidad;
      this.partida.toques += 1;
      rebotarDesde(m, l.x, l.y);
      this.eventos.push({ tipo: 'toque', x: l.x, y: l.y, dano: def.dano });
      return;
    }
  }

  private aparecer(dt: number): void {
    this.relojExtra -= dt;
    if (this.relojExtra <= 0) {
      this.relojExtra += APARICION.cadaExtra;
      this.pendientes += 1;
    }
    for (const m of this.microbios) {
      if (m.estado === 'libre' && this.pendientes > 0) {
        if (this.ubicar(m)) this.pendientes -= 1;
      } else if (m.estado === 'aviso') {
        m.reloj -= dt;
        if (m.reloj > 0) continue;
        // El lente pudo acercarse durante el aviso: en ese caso se anuncia en otro lugar.
        if (this.lugarJusto(m.x, m.y)) {
          m.estado = 'activo';
          m.reloj = 0;
        } else if (!this.ubicar(m)) {
          this.pendientes += 1;
        }
      }
    }
    // Con todos en pantalla no se acumulan apariciones.
    if (this.microbios.every((m) => m.estado !== 'libre')) this.pendientes = 0;
  }

  private ubicar(m: Microbio): boolean {
    m.estado = 'libre';
    for (let i = 0; i < APARICION.intentos; i++) {
      const x = this.azar.entre(this.zona.x, this.zona.x + this.zona.ancho);
      const y = this.azar.entre(this.zona.y, this.zona.y + this.zona.alto);
      if (!this.lugarJusto(x, y)) continue;
      m.tipo = this.azar.elegir(tiposDelDia(this.partida.dia));
      m.estado = 'aviso';
      m.x = x;
      m.y = y;
      m.rumbo = this.azar.entre(-Math.PI, Math.PI);
      m.reloj = APARICION.aviso;
      m.rebote = 0;
      return true;
    }
    return false;
  }

  private lugarJusto(x: number, y: number): boolean {
    for (const l of this.lentes) {
      const enViaje = l.estado === 'arrastrado' || l.estado === 'regresando';
      if (enViaje && Math.hypot(l.x - x, l.y - y) < APARICION.distanciaLente) return false;
    }
    return this.prohibidos.every((p) => Math.hypot(p.x - x, p.y - y) >= APARICION.distanciaDestino);
  }
}
