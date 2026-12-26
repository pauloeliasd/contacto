/** Máquina de estados de la partida. La fase 2 agregará mañana y limpieza. */
export type Fase = 'inicio' | 'noche' | 'resumen' | 'derrota';

const TRANSICIONES: Record<Fase, readonly Fase[]> = {
  inicio: ['noche'],
  noche: ['resumen', 'derrota'],
  resumen: ['noche'],
  derrota: ['inicio'],
};

export function transicion(desde: Fase, hacia: Fase): Fase {
  if (!TRANSICIONES[desde].includes(hacia)) {
    throw new Error(`Transición inválida: ${desde} → ${hacia}`);
  }
  return hacia;
}
