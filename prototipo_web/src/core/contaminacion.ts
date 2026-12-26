import { CONTAMINACION as C } from '../config/balance.ts';
import type { Estuche } from './tipos.ts';

export type Estado = 'limpio' | 'sucio' | 'peligroso' | 'critico';

export function limitar(valor: number): number {
  return Math.min(C.max, Math.max(0, valor));
}

export function estadoDe(valor: number): Estado {
  if (valor >= C.critico) return 'critico';
  if (valor >= C.peligroso) return 'peligroso';
  if (valor >= C.sucio) return 'sucio';
  return 'limpio';
}

export function perdido(estuche: Estuche): boolean {
  return estuche.contaminacion >= C.max;
}

/** Lo que tendrá el estuche después de guardar un lente. */
export function estucheTrasGuardar(estuche: number, lente: number): number {
  return limitar(estuche + lente * C.transferencia);
}

/** Lo que tendrá el estuche a la mañana siguiente. */
export function estucheManana(estuche: number): number {
  return limitar(estuche + C.nocheFijo + estuche * C.nocheProporcion);
}

/** Aplica la noche: crece el estuche y luego cada lente guardado se promedia con él. */
export function pasarNoche(estuche: Estuche): void {
  estuche.contaminacion = estucheManana(estuche.contaminacion);
  for (const c of Object.values(estuche.compartimentos)) {
    if (c.lente) c.lente.contaminacion = (c.lente.contaminacion + estuche.contaminacion) / 2;
  }
}

/** Valor para mostrar. Redondea hacia abajo: solo se lee 100 cuando de verdad se llegó a 100. */
export function mostrar(valor: number): string {
  return String(Math.floor(valor));
}
