import { CROSSED_CASE } from '../config/balance.ts';
import type { Compartimento, Lado, Lente, Receta } from './tipos.ts';

export type Rechazo = 'Lado equivocado' | 'Receta distinta';

export function ladoOpuesto(lado: Lado): Lado {
  return lado === 'derecho' ? 'izquierdo' : 'derecho';
}

/** Compartimento donde se guarda el lente de un ojo. */
export function compartimentoPara(ojo: Lado, cruzado: boolean = CROSSED_CASE): Lado {
  return cruzado ? ladoOpuesto(ojo) : ojo;
}

/** Ojo al que vuelve el lente de un compartimento: es la regla inversa. */
export function ojoPara(compartimento: Lado, cruzado: boolean = CROSSED_CASE): Lado {
  return cruzado ? ladoOpuesto(compartimento) : compartimento;
}

export function recetasIguales(a: Receta, b: Receta): boolean {
  return a.esfera === b.esfera && a.cilindro === b.cilindro && a.eje === b.eje;
}

/** Devuelve la causa del rechazo, o null si el lente puede guardarse ahí. Nunca mira de quién es. */
export function rechazoAlGuardar(lente: Lente, destino: Compartimento): Rechazo | null {
  if (compartimentoPara(lente.ojo) !== destino.lado) return 'Lado equivocado';
  if (!recetasIguales(lente.receta, destino.receta)) return 'Receta distinta';
  return null;
}

export function textoReceta(r: Receta): string {
  const partes = [r.esfera.toFixed(2)];
  if (r.cilindro !== 0) partes.push(r.cilindro.toFixed(2));
  if (r.eje !== null) partes.push(`${r.eje}°`);
  return partes.join(' / ').replaceAll('-', '−');
}
