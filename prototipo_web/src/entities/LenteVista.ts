import Phaser from 'phaser';
import { CONTAMINACION, LENTE } from '../config/balance.ts';
import { COLOR } from '../config/layout.ts';
import type { LenteEnCampo } from '../core/campo.ts';

/** Velocidad a la que el estiramiento llega a su máximo, y cuánto se estira. */
const VELOCIDAD_ESTIRE = 1600;
const ESTIRE = 0.28;
const TEMBLOR = 0.03;

const LIMPIO = Phaser.Display.Color.ValueToColor(COLOR.lente);
const SUCIO = Phaser.Display.Color.ValueToColor(COLOR.lenteSucio);

export class LenteVista {
  private readonly modelo: LenteEnCampo;
  private readonly disco: Phaser.GameObjects.Arc;
  private readonly brillo: Phaser.GameObjects.Arc;
  private readonly cuerpo: Phaser.GameObjects.Container;
  private contaminacion = -1;

  constructor(escena: Phaser.Scene, modelo: LenteEnCampo) {
    this.modelo = modelo;
    this.disco = escena.add.circle(0, 0, LENTE.radioVisual).setStrokeStyle(4, COLOR.claro);
    this.brillo = escena.add.circle(-11, -12, 7, 0xffffff, 0.85);
    this.cuerpo = escena.add.container(modelo.x, modelo.y, [this.disco, this.brillo]).setDepth(10);
  }

  actualizar(dt: number, tiempo: number): void {
    const { modelo: m, cuerpo } = this;
    const vx = (m.x - cuerpo.x) / Math.max(dt, 0.001);
    const vy = (m.y - cuerpo.y) / Math.max(dt, 0.001);
    cuerpo.setPosition(m.x, m.y);
    // Se estira en la dirección en que se mueve, como algo blando.
    const estire = Math.min(1, Math.hypot(vx, vy) / VELOCIDAD_ESTIRE) * ESTIRE;
    if (estire > 0.01) cuerpo.setRotation(Math.atan2(vy, vx));
    const temblor = m.estado === 'arrastrado' ? Math.sin(tiempo * 9) * TEMBLOR : 0;
    cuerpo.setScale(1 + estire + temblor, 1 - estire * 0.7 - temblor);
    // Parpadea mientras es inmune.
    cuerpo.setAlpha(m.inmunidad > 0 && Math.sin(tiempo * 40) > 0 ? 0.35 : 1);
    if (this.contaminacion !== m.lente.contaminacion) {
      this.contaminacion = m.lente.contaminacion;
      const t = this.contaminacion / CONTAMINACION.max;
      const c = Phaser.Display.Color.Interpolate.ColorWithColor(LIMPIO, SUCIO, 1, Math.min(1, t * 2));
      this.disco.setFillStyle(Phaser.Display.Color.GetColor(c.r, c.g, c.b), 0.55 + t * 0.4);
    }
  }
}
