import type Phaser from 'phaser';
import { APARICION, MICROBIOS } from '../config/balance.ts';
import { COLOR } from '../config/layout.ts';
import type { Microbio } from '../core/microbios.ts';

/** Figura simple de un microbio. Se reutiliza: nunca se crea ni se destruye durante la noche. */
export class MicrobioVista {
  private readonly modelo: Microbio;
  private readonly cuerpo: Phaser.GameObjects.Arc;
  private readonly ojo: Phaser.GameObjects.Arc;
  private readonly aviso: Phaser.GameObjects.Arc;
  private readonly signo: Phaser.GameObjects.Text;
  private readonly fase: number;

  constructor(escena: Phaser.Scene, modelo: Microbio, indice: number) {
    this.modelo = modelo;
    this.fase = indice * 1.7;
    this.cuerpo = escena.add.circle(0, 0, 1).setDepth(5).setVisible(false);
    this.ojo = escena.add.circle(0, 0, 6, COLOR.borde).setDepth(5).setVisible(false);
    this.aviso = escena.add.circle(0, 0, 1).setStrokeStyle(4, COLOR.acento).setDepth(5).setVisible(false);
    this.signo = escena.add.text(0, 0, '!', { fontSize: '34px', fontStyle: 'bold', color: COLOR.textoAcento })
      .setOrigin(0.5).setDepth(5).setVisible(false);
  }

  actualizar(tiempo: number, objetivo: { x: number; y: number } | null): void {
    const m = this.modelo;
    const def = MICROBIOS[m.tipo];
    const activo = m.estado === 'activo';
    const avisando = m.estado === 'aviso';
    this.cuerpo.setVisible(activo);
    this.ojo.setVisible(activo);
    this.aviso.setVisible(avisando);
    this.signo.setVisible(avisando);
    if (avisando) {
      const avance = 1 - m.reloj / APARICION.aviso;
      this.aviso.setPosition(m.x, m.y).setRadius(def.radio * (1.6 - 0.6 * avance)).setAlpha(0.4 + 0.6 * avance);
      this.signo.setPosition(m.x, m.y);
    } else if (activo) {
      const onda = Math.sin(tiempo * 5 + this.fase) * 0.06;
      this.cuerpo.setPosition(m.x, m.y).setRadius(def.radio).setScale(1 + onda, 1 - onda)
        .setFillStyle(def.color).setStrokeStyle(5, COLOR.borde);
      const angulo = objetivo ? Math.atan2(objetivo.y - m.y, objetivo.x - m.x) : m.rumbo;
      this.ojo.setPosition(m.x + Math.cos(angulo) * 11, m.y + Math.sin(angulo) * 11);
    }
  }
}
