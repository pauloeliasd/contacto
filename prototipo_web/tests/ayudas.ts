import { COMPARTIMENTOS, OJOS, ZONA } from '../src/config/layout.ts';
import { Campo } from '../src/core/campo.ts';
import { compartimentoPara } from '../src/core/emparejamiento.ts';
import { Partida } from '../src/core/partida.ts';
import type { Lado } from '../src/core/tipos.ts';

export const GEOMETRIA = { zona: ZONA, ojos: OJOS, compartimentos: COMPARTIMENTOS };
export const CUADRO = 1 / 60;

export function nocheNueva(semilla: number, dia = 1): { partida: Partida; campo: Campo } {
  const partida = new Partida(semilla);
  partida.dia = dia - 1;
  partida.empezarNoche();
  return { partida, campo: new Campo(partida, GEOMETRIA) };
}

export function sinMicrobios(campo: Campo): void {
  campo.microbios.length = 0;
}

export function simular(campo: Campo, segundos: number): void {
  for (let t = 0; t < segundos; t += CUADRO) campo.avanzar(CUADRO);
}

/** Lleva el lente de un ojo a un compartimento en línea recta y lo suelta. */
export function llevar(campo: Campo, ojo: Lado, compartimento: Lado = compartimentoPara(ojo)): void {
  campo.tomar(OJOS[ojo].x, OJOS[ojo].y);
  campo.apuntar(COMPARTIMENTOS[compartimento].x, COMPARTIMENTOS[compartimento].y);
  simular(campo, 1.2);
  campo.soltar();
}
