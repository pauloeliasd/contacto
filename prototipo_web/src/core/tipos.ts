export type Lado = 'izquierdo' | 'derecho';
export const LADOS: readonly Lado[] = ['derecho', 'izquierdo'];

export interface Punto { x: number; y: number }
export interface Rect { x: number; y: number; ancho: number; alto: number }

/** Valores en dioptrías. `eje` solo existe si hay astigmatismo. */
export interface Receta { esfera: number; cilindro: number; eje: number | null }

export interface Lente {
  id: number;
  /** Ojo para el que está hecho. */
  ojo: Lado;
  receta: Receta;
  contaminacion: number;
}

export interface Compartimento {
  lado: Lado;
  /** Receta del lente que corresponde guardar aquí. */
  receta: Receta;
  lente: Lente | null;
}

export interface Estuche {
  dueno: string;
  contaminacion: number;
  compartimentos: Record<Lado, Compartimento>;
}

export type TipoMicrobio = 'coco';
export type Movimiento = 'deriva';

export interface DefMicrobio {
  nombre: string;
  desdeDia: number;
  velocidad: number;
  dano: number;
  radio: number;
  movimiento: Movimiento;
  giro: number;
  color: number;
}
