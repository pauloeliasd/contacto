import { describe, expect, it } from 'vitest';
import { Azar } from '../src/core/azar.ts';
import {
  estadoDe, estucheManana, estucheTrasGuardar, limitar, mostrar, pasarNoche, perdido,
} from '../src/core/contaminacion.ts';
import { compartimentoPara, ojoPara, rechazoAlGuardar, textoReceta } from '../src/core/emparejamiento.ts';
import { transicion } from '../src/core/estados.ts';
import { LADOS, type Compartimento, type Estuche, type Lente, type Receta } from '../src/core/tipos.ts';

const receta = (esfera: number, cilindro = 0, eje: number | null = null): Receta => ({ esfera, cilindro, eje });
const lente = (r: Receta, contaminacion = 0): Lente => ({ id: 1, ojo: 'derecho', receta: r, contaminacion });
const hueco = (lado: 'izquierdo' | 'derecho', r: Receta): Compartimento => ({ lado, receta: r, lente: null });
const estuche = (contaminacion: number): Estuche => ({
  dueno: 'Ana', contaminacion, compartimentos: { izquierdo: hueco('izquierdo', receta(-1)), derecho: hueco('derecho', receta(-2)) },
});

describe('regla del cruce', () => {
  it('cruza los lados al guardar', () => {
    expect(compartimentoPara('derecho', true)).toBe('izquierdo');
    expect(compartimentoPara('izquierdo', true)).toBe('derecho');
  });
  it('se puede desactivar', () => {
    expect(compartimentoPara('derecho', false)).toBe('derecho');
  });
  it('la devolución es la inversa', () => {
    for (const cruzado of [true, false]) {
      for (const ojo of LADOS) expect(ojoPara(compartimentoPara(ojo, cruzado), cruzado)).toBe(ojo);
    }
  });
});

describe('validación de destino', () => {
  it('acepta lado y receta correctos', () => {
    expect(rechazoAlGuardar(lente(receta(-1.5)), hueco('izquierdo', receta(-1.5)))).toBeNull();
  });
  it('rechaza la misma receta en el lado contrario', () => {
    expect(rechazoAlGuardar(lente(receta(-1.5)), hueco('derecho', receta(-1.5)))).toBe('Lado equivocado');
  });
  it('rechaza si difiere esfera, cilindro o eje', () => {
    const l = lente(receta(-1.5, -0.75, 90));
    for (const r of [receta(-1.75, -0.75, 90), receta(-1.5, -1.25, 90), receta(-1.5, -0.75, 80)]) {
      expect(rechazoAlGuardar(l, hueco('izquierdo', r))).toBe('Receta distinta');
    }
  });
  it('escribe la receta', () => {
    expect(textoReceta(receta(-2.5))).toBe('−2.50');
    expect(textoReceta(receta(-2.5, -0.75, 90))).toBe('−2.50 / −0.75 / 90°');
  });
});

describe('contaminación', () => {
  it('el estuche suma la mitad del lente', () => {
    expect(estucheTrasGuardar(10, 40)).toBe(30);
  });
  it('crece 3 más el 10 % por la noche y luego promedia los lentes', () => {
    const e = estuche(50);
    e.compartimentos.izquierdo.lente = lente(receta(-1), 20);
    pasarNoche(e);
    expect(e.contaminacion).toBeCloseTo(58);
    expect(e.compartimentos.izquierdo.lente.contaminacion).toBeCloseTo(39);
    expect(e.contaminacion).toBe(estucheManana(50));
  });
  it('se mantiene entre 0 y 100', () => {
    expect(limitar(-5)).toBe(0);
    expect(estucheTrasGuardar(90, 100)).toBe(100);
    expect(estucheManana(99)).toBe(100);
  });
  it('se pierde exactamente en 100', () => {
    expect(perdido(estuche(99.99))).toBe(false);
    expect(mostrar(99.99)).toBe('99');
    expect(perdido(estuche(100))).toBe(true);
  });
  it('separa los cuatro estados', () => {
    expect([0, 29, 30, 59, 60, 84, 85, 99].map(estadoDe)).toEqual([
      'limpio', 'limpio', 'sucio', 'sucio', 'peligroso', 'peligroso', 'critico', 'critico',
    ]);
  });
});

it('la máquina de estados rechaza saltos inválidos', () => {
  expect(transicion('inicio', 'noche')).toBe('noche');
  expect(() => transicion('derrota', 'noche')).toThrow();
});

it('el azar con la misma semilla se repite', () => {
  const serie = (s: number) => { const a = new Azar(s); return Array.from({ length: 50 }, () => a.siguiente()); };
  expect(serie(7)).toEqual(serie(7));
  expect(serie(7)).not.toEqual(serie(8));
});
