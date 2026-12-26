import type { DefMicrobio, TipoMicrobio } from '../core/tipos.ts';

/** Todos los números que cambian cómo se juega. Distancias en px, tiempos en s, velocidades en px/s. */

/** Regla del cruce: el ojo derecho va en el compartimento izquierdo y viceversa. */
export const CROSSED_CASE = true;

export const LENTE = {
  radioVisual: 34,
  /** El radio de colisión es menor que el dibujo, a favor del jugador. */
  factorColision: 0.8,
  /** Distancia máxima al centro del lente para poder tomarlo. */
  radioAgarre: 66,
  /** Rapidez con que alcanza al puntero (1/s). Más alto = menos inercia. */
  seguimiento: 28,
  /** Tope de velocidad: evita cruzar la zona de un latigazo sin esquivar. */
  velocidadMax: 1100,
  /** Al soltarlo en el aire, lo que tarda en volver al origen. */
  tiempoRegreso: 0.6,
  /** Inmunidad tras un toque. */
  inmunidad: 0.8,
  /** En táctil, cuánto se dibuja por encima del dedo. */
  alturaSobreDedo: 60,
} as const;

export const DESTINO = {
  radio: 48,
  /** Alcance del imán, medido desde el borde del destino. Soltar dentro de él cuenta como dejarlo ahí. */
  alcanceIman: 40,
  /** 0 = sin imán, 1 = se pega por completo al centro. */
  fuerzaIman: 0.6,
} as const;

export const CONTAMINACION = {
  max: 100,
  /** Lo que gana el lente al dejarlo en un destino incorrecto. */
  errorDestino: 5,
  /** Fracción de la contaminación del lente que pasa al estuche al guardarlo. */
  transferencia: 0.5,
  /** Crecimiento nocturno del estuche: fijo + proporción de su valor. */
  nocheFijo: 3,
  nocheProporcion: 0.1,
  /** Desde qué valor empieza cada estado. */
  sucio: 30,
  peligroso: 60,
  critico: 85,
} as const;

/** Un microbio nuevo se agrega aquí, sin tocar las escenas. */
export const MICROBIOS: Record<TipoMicrobio, DefMicrobio> = {
  coco: {
    nombre: 'Coco',
    desdeDia: 1,
    velocidad: 50,
    dano: 8,
    radio: 28,
    movimiento: 'deriva',
    /** Giro máximo (rad/s): limitado, para que siempre se pueda esquivar. */
    giro: 2.6,
    color: 0x9bc53d,
  },
};

export const DERIVA = {
  /** Cada cuánto cambia de rumbo, entre mínimo y máximo. */
  cambioMin: 0.9,
  cambioMax: 2.4,
} as const;

export const REBOTE = {
  /** Tras tocar un lente, el microbio se aleja a esta velocidad durante este tiempo. */
  velocidad: 260,
  duracion: 0.45,
} as const;

export const APARICION = {
  /** Aviso antes de que un microbio aparezca. */
  aviso: 0.6,
  /** Distancia mínima al lente que se está moviendo. */
  distanciaLente: 180,
  /** Distancia mínima al centro de ojos y compartimentos. */
  distanciaDestino: 120,
  /** Cada cuánto llega un microbio extra si la fase se alarga. */
  cadaExtra: 15,
  /** Máximo simultáneo: base el día 1, más un incremento por día, hasta el tope. */
  maxBase: 3,
  maxPorDia: 0.85,
  maxTope: 14,
  /** Fracción del máximo que ya está presente al empezar. */
  fraccionInicial: 0.6,
  /** Intentos por paso para hallar un lugar justo; si no hay, se reintenta después. */
  intentos: 12,
} as const;

export const RECETA = {
  /** En dioptrías: miopía de -0.50 a -6.00 en pasos de 0.25. */
  esferaMin: 0.5,
  esferaMax: 6,
  esferaPaso: 0.25,
} as const;

export const SIMULACION = {
  /** Paso fijo de la simulación. */
  paso: 1 / 240,
  /** Tiempo máximo que se simula por cuadro, para no dar saltos tras una pausa. */
  maxPorCuadro: 0.1,
} as const;
