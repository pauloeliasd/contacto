import type { Campo } from '../core/campo.ts';
import type { Partida } from '../core/partida.ts';

const parametros = new URLSearchParams(window.location.search);

export const DEBUG = parametros.get('debug') === '1';

/** Semilla de la partida: `?semilla=123` la fija; si no, es distinta cada vez. */
export function nuevaSemilla(): number {
  const fija = Number.parseInt(parametros.get('semilla') ?? '', 10);
  return Number.isNaN(fija) ? Math.floor(Math.random() * 2 ** 32) : fija;
}

/** En depuración deja la partida a la vista de la consola y de las pruebas en navegador. */
export function exponer(partida: Partida, campo: Campo | null): void {
  if (DEBUG) Object.assign(window, { contacto: { partida, campo } });
}
