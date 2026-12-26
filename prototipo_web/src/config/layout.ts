import type { Lado, Punto, Rect } from '../core/tipos.ts';

/** Posiciones, tamaños y colores de pantalla. No cambian las reglas. */

export const PANTALLA = { ancho: 1280, alto: 720 } as const;

/** Zona donde se mueven los microbios: entre los ojos y la repisa. */
export const ZONA: Rect = { x: 230, y: 285, ancho: 820, alto: 235 };

/** La persona mira de frente: su ojo derecho queda a la izquierda de la pantalla. */
export const OJOS: Record<Lado, Punto> = {
  derecho: { x: 500, y: 175 },
  izquierdo: { x: 780, y: 175 },
};

/** En el estuche, I se dibuja a la izquierda y D a la derecha. */
export const COMPARTIMENTOS: Record<Lado, Punto> = {
  izquierdo: { x: 560, y: 622 },
  derecho: { x: 720, y: 622 },
};

export const COLOR = {
  fondo: 0x12263a,
  zona: 0x183349,
  repisa: 0x2c5068,
  borde: 0x0b1622,
  claro: 0xf1faee,
  texto: '#f1faee',
  textoSuave: '#a8c5d6',
  acento: 0xffd166,
  textoAcento: '#ffd166',
  textoMalo: '#ff8a80',
  textoOscuro: '#0b1622',
  irisOjo: 0x3d8ea8,
  lente: 0x8ecae6,
  lenteSucio: 0x8a9a3b,
  estado: { limpio: 0x57cc99, sucio: 0xe9c46a, peligroso: 0xf4a261, critico: 0xe63946 },
} as const;

export const FUENTE = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif';
