import { APARICION, DERIVA, MICROBIOS, REBOTE } from '../config/balance.ts';
import type { Azar } from './azar.ts';
import type { Movimiento, Punto, Rect, TipoMicrobio } from './tipos.ts';

export interface Microbio {
  tipo: TipoMicrobio;
  /** `libre`: disponible para reutilizar. `aviso`: anunciándose, aún no hace daño. */
  estado: 'libre' | 'aviso' | 'activo';
  x: number;
  y: number;
  /** Rumbo actual en radianes. */
  rumbo: number;
  /** Tiempo que falta para el siguiente cambio (fin del aviso o nuevo rumbo). */
  reloj: number;
  /** Tiempo de rebote restante tras tocar un lente. */
  rebote: number;
  objetivo: Punto;
}

export function crearMicrobio(): Microbio {
  return { tipo: 'coco', estado: 'libre', x: 0, y: 0, rumbo: 0, reloj: 0, rebote: 0, objetivo: { x: 0, y: 0 } };
}

export function maximoMicrobios(dia: number): number {
  return Math.min(APARICION.maxTope, Math.floor(APARICION.maxBase + (dia - 1) * APARICION.maxPorDia));
}

export function microbiosIniciales(dia: number): number {
  return Math.ceil(maximoMicrobios(dia) * APARICION.fraccionInicial);
}

export function tiposDelDia(dia: number): TipoMicrobio[] {
  return (Object.keys(MICROBIOS) as TipoMicrobio[]).filter((t) => MICROBIOS[t].desdeDia <= dia);
}

/** Gira de `actual` hacia `deseado` sin pasar de `maximo` radianes. */
export function girarHacia(actual: number, deseado: number, maximo: number): number {
  const diferencia = Math.atan2(Math.sin(deseado - actual), Math.cos(deseado - actual));
  return actual + Math.max(-maximo, Math.min(maximo, diferencia));
}

type Mover = (m: Microbio, dt: number, zona: Rect, azar: Azar) => void;

const MOVIMIENTOS: Record<Movimiento, Mover> = {
  /** Va hacia puntos al azar. El promedio de dos azares lo lleva más por el centro, donde se juega. */
  deriva(m, dt, zona, azar) {
    m.reloj -= dt;
    if (m.reloj <= 0) {
      m.reloj = azar.entre(DERIVA.cambioMin, DERIVA.cambioMax);
      m.objetivo.x = zona.x + (zona.ancho * (azar.siguiente() + azar.siguiente())) / 2;
      m.objetivo.y = zona.y + zona.alto * azar.siguiente();
    }
    const def = MICROBIOS[m.tipo];
    m.rumbo = girarHacia(m.rumbo, Math.atan2(m.objetivo.y - m.y, m.objetivo.x - m.x), def.giro * dt);
    m.x += Math.cos(m.rumbo) * def.velocidad * dt;
    m.y += Math.sin(m.rumbo) * def.velocidad * dt;
  },
};

export function moverMicrobio(m: Microbio, dt: number, zona: Rect, azar: Azar): void {
  if (m.rebote > 0) {
    m.rebote -= dt;
    m.x += Math.cos(m.rumbo) * REBOTE.velocidad * dt;
    m.y += Math.sin(m.rumbo) * REBOTE.velocidad * dt;
  } else {
    MOVIMIENTOS[MICROBIOS[m.tipo].movimiento](m, dt, zona, azar);
  }
  m.x = Math.min(zona.x + zona.ancho, Math.max(zona.x, m.x));
  m.y = Math.min(zona.y + zona.alto, Math.max(zona.y, m.y));
}

export function rebotarDesde(m: Microbio, x: number, y: number): void {
  m.rumbo = Math.atan2(m.y - y, m.x - x);
  m.rebote = REBOTE.duracion;
}
