import type Phaser from 'phaser';
import { COLOR } from '../config/layout.ts';
import type { Punto } from '../core/tipos.ts';

const RADIO = 64;
const MIRADA = 20;

/** Ojo simple del prototipo: globo, iris y pupila que siguen un punto. */
export class OjoVista {
  private readonly x: number;
  private readonly y: number;
  private readonly iris: Phaser.GameObjects.Arc;
  private readonly pupila: Phaser.GameObjects.Arc;

  constructor(escena: Phaser.Scene, { x, y }: Punto) {
    this.x = x;
    this.y = y;
    escena.add.circle(x, y, RADIO, 0xffffff).setStrokeStyle(6, COLOR.borde);
    this.iris = escena.add.circle(x, y, 30, COLOR.irisOjo).setStrokeStyle(4, COLOR.borde);
    this.pupila = escena.add.circle(x, y, 14, COLOR.borde);
  }

  /** Con null mira al frente. */
  mirar(punto: Punto | null): void {
    let dx = 0;
    let dy = 0;
    if (punto) {
      const d = Math.max(1, Math.hypot(punto.x - this.x, punto.y - this.y));
      const alcance = Math.min(1, d / RADIO) * MIRADA;
      dx = ((punto.x - this.x) / d) * alcance;
      dy = ((punto.y - this.y) / d) * alcance;
    }
    this.iris.setPosition(this.x + dx, this.y + dy);
    this.pupila.setPosition(this.x + dx * 1.2, this.y + dy * 1.2);
  }
}
