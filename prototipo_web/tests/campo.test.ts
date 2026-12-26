import { describe, expect, it } from 'vitest';
import { APARICION, LENTE, MICROBIOS } from '../src/config/balance.ts';
import { COMPARTIMENTOS, OJOS } from '../src/config/layout.ts';
import { distanciaASegmento, type Campo } from '../src/core/campo.ts';
import { crearMicrobio, girarHacia, maximoMicrobios } from '../src/core/microbios.ts';
import { CUADRO, llevar, nocheNueva, simular, sinMicrobios } from './ayudas.ts';

function lenteDe(campo: Campo, ojo: 'derecho' | 'izquierdo') {
  const l = campo.lentes.find((x) => x.lente.ojo === ojo);
  if (!l) throw new Error('falta el lente');
  return l;
}

describe('arrastre', () => {
  it('guardar ambos lentes completa la noche', () => {
    const { partida, campo } = nocheNueva(1);
    sinMicrobios(campo);
    llevar(campo, 'derecho');
    llevar(campo, 'izquierdo');
    expect(campo.sacarEventos().map((e) => e.tipo)).toEqual(['guardado', 'guardado', 'completa']);
    partida.terminarNoche();
    expect(partida.fase).toBe('resumen');
    expect(partida.resumen).toEqual({ alGuardar: 0, manana: 3, toques: 0 });
  });

  it('el lado equivocado rebota al ojo y ensucia 5', () => {
    const { partida, campo } = nocheNueva(1);
    sinMicrobios(campo);
    llevar(campo, 'derecho', 'derecho');
    expect(campo.sacarEventos()[0]).toMatchObject({ tipo: 'rechazo', causa: 'Lado equivocado' });
    const l = lenteDe(campo, 'derecho');
    expect(l.estado).toBe('regresando');
    simular(campo, LENTE.tiempoRegreso + 0.05);
    expect(l).toMatchObject({ estado: 'reposo', x: OJOS.derecho.x, y: OJOS.derecho.y });
    expect(l.lente.contaminacion).toBe(5);
    expect(partida.estuche.contaminacion).toBe(0);
  });

  it('soltar en el aire lo devuelve en 0.6 s y se puede atrapar en el camino', () => {
    const { campo } = nocheNueva(1);
    sinMicrobios(campo);
    campo.tomar(OJOS.derecho.x, OJOS.derecho.y);
    campo.apuntar(400, 400);
    simular(campo, 0.8);
    campo.soltar();
    simular(campo, 0.3);
    const l = lenteDe(campo, 'derecho');
    expect(l.estado).toBe('regresando');
    expect(campo.tomar(l.x, l.y)).toBe(true);
    expect(l.estado).toBe('arrastrado');
  });

  it('un lente guardado ya no se puede tomar', () => {
    const { campo } = nocheNueva(1);
    sinMicrobios(campo);
    llevar(campo, 'derecho');
    expect(campo.tomar(COMPARTIMENTOS.izquierdo.x, COMPARTIMENTOS.izquierdo.y)).toBe(false);
  });
});

describe('microbios', () => {
  /** Deja un único coco activo en un punto. */
  function unCoco(campo: Campo, x: number, y: number) {
    const m = { ...crearMicrobio(), estado: 'activo' as const, x, y, reloj: 99, objetivo: { x, y } };
    campo.microbios.splice(0, campo.microbios.length, m);
    return m;
  }

  it('un toque ensucia una sola vez durante la inmunidad y el microbio se aleja', () => {
    const { partida, campo } = nocheNueva(1);
    const m = unCoco(campo, 500, 400);
    campo.tomar(OJOS.derecho.x, OJOS.derecho.y);
    campo.apuntar(500, 400);
    simular(campo, 0.6);
    const l = lenteDe(campo, 'derecho');
    expect(l.lente.contaminacion).toBe(MICROBIOS.coco.dano);
    expect(partida.toques).toBe(1);
    expect(Math.hypot(m.x - l.x, m.y - l.y)).toBeGreaterThan(MICROBIOS.coco.radio);
  });

  it('el lente es vulnerable al regresar, pero no en el ojo', () => {
    const { campo } = nocheNueva(1);
    sinMicrobios(campo);
    campo.tomar(OJOS.derecho.x, OJOS.derecho.y);
    campo.apuntar(500, 500);
    simular(campo, 0.8);
    unCoco(campo, 500, 350);
    campo.soltar();
    simular(campo, 0.7);
    const l = lenteDe(campo, 'derecho');
    expect(l.lente.contaminacion).toBe(MICROBIOS.coco.dano);
    unCoco(campo, l.x, l.y);
    simular(campo, 2);
    expect(l.lente.contaminacion).toBe(MICROBIOS.coco.dano);
  });

  it('detecta el toque aunque el lente pase de largo en un cuadro', () => {
    expect(distanciaASegmento(50, 10, 0, 0, 100, 0)).toBe(10);
    expect(distanciaASegmento(5, 0, 0, 0, 0, 0)).toBe(5);
  });

  it('gira como máximo lo permitido, por el lado corto', () => {
    expect(girarHacia(0, 1, 0.2)).toBeCloseTo(0.2);
    expect(girarHacia(3, -3, 0.1)).toBeCloseTo(3.1);
  });

  it('el máximo va de 3 el día 1 a 14', () => {
    expect(maximoMicrobios(1)).toBe(3);
    expect(maximoMicrobios(14)).toBe(14);
    expect(maximoMicrobios(99)).toBe(14);
  });

  it('toda aparición se avisa y ocurre lejos del lente en movimiento', () => {
    for (let semilla = 1; semilla <= 40; semilla++) {
      const { campo } = nocheNueva(semilla, 14);
      const l = lenteDe(campo, 'derecho');
      campo.tomar(l.x, l.y);
      const avisado = campo.microbios.map(() => 0);
      const antes = campo.microbios.map((m) => m.estado);
      for (let t = 0; t < 40; t += CUADRO) {
        campo.apuntar(640 + 380 * Math.sin(t * 1.3), 400 + 100 * Math.sin(t * 2.1));
        campo.avanzar(CUADRO);
        campo.microbios.forEach((m, i) => {
          if (m.estado === 'aviso') avisado[i] = (avisado[i] ?? 0) + CUADRO;
          if (m.estado === 'activo' && antes[i] === 'aviso') {
            expect(avisado[i]).toBeGreaterThanOrEqual(APARICION.aviso - 2 * CUADRO);
            // Margen: ambos pueden moverse durante el resto del cuadro.
            expect(Math.hypot(m.x - l.x, m.y - l.y)).toBeGreaterThan(APARICION.distanciaLente - 40);
          }
          antes[i] = m.estado;
        });
      }
    }
  });
});

describe('derrota y repetición', () => {
  it('guardar un lente que lleva el estuche a 100 termina la partida', () => {
    const { partida, campo } = nocheNueva(1);
    sinMicrobios(campo);
    partida.estuche.contaminacion = 90;
    lenteDe(campo, 'derecho').lente.contaminacion = 20;
    llevar(campo, 'derecho');
    expect(partida.fase).toBe('derrota');
    expect(partida.causaDerrota).toContain('Tenía 90');
    expect(campo.terminado).toBe(true);
  });

  it('el crecimiento nocturno también puede terminar la partida', () => {
    const { partida, campo } = nocheNueva(1);
    sinMicrobios(campo);
    partida.estuche.contaminacion = 95;
    llevar(campo, 'derecho');
    llevar(campo, 'izquierdo');
    partida.terminarNoche();
    expect(partida.fase).toBe('derrota');
  });

  it('la misma semilla con las mismas acciones da la misma partida', () => {
    const jugar = (semilla: number) => {
      const { partida, campo } = nocheNueva(semilla, 8);
      llevar(campo, 'derecho');
      llevar(campo, 'izquierdo');
      return JSON.stringify([partida.nombre, partida.lentes, partida.toques, campo.microbios]);
    };
    expect(jugar(5)).toBe(jugar(5));
    expect(jugar(5)).not.toBe(jugar(6));
  });
});
