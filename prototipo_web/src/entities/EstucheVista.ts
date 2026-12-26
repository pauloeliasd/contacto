import type Phaser from 'phaser';
import { CONTAMINACION, DESTINO } from '../config/balance.ts';
import { COLOR, COMPARTIMENTOS } from '../config/layout.ts';
import { estadoDe, mostrar, type Estado } from '../core/contaminacion.ts';
import type { Estuche } from '../core/tipos.ts';
import { texto } from '../scenes/ui.ts';

const NOMBRE_ESTADO: Record<Estado, string> = {
  limpio: '✓ Limpio', sucio: '~ Sucio', peligroso: '! Peligroso', critico: '!! Crítico',
};
const BARRA = { x: 850, y: 640, ancho: 260, alto: 22 } as const;

export class EstucheVista {
  private readonly estuche: Estuche;
  private readonly barra: Phaser.GameObjects.Rectangle;
  private readonly estado: Phaser.GameObjects.Text;
  private readonly fondos: Phaser.GameObjects.Arc[] = [];
  private mostrada = -1;

  constructor(escena: Phaser.Scene, estuche: Estuche) {
    this.estuche = estuche;
    const { izquierdo: i, derecho: d } = COMPARTIMENTOS;
    escena.add.rectangle((i.x + d.x) / 2, i.y, d.x - i.x + 4, 34, COLOR.claro).setStrokeStyle(5, COLOR.borde);
    for (const [p, letra, lado] of [[i, 'I', -1], [d, 'D', 1]] as const) {
      this.fondos.push(escena.add.circle(p.x, p.y, DESTINO.radio).setStrokeStyle(7, COLOR.claro));
      texto(escena, p.x + lado * 78, p.y, letra, 48).setFontStyle('bold');
    }
    texto(escena, BARRA.x, 590, `Estuche de ${estuche.dueno}`, 26).setOrigin(0, 0.5);
    escena.add.rectangle(BARRA.x, BARRA.y, BARRA.ancho, BARRA.alto, COLOR.borde).setOrigin(0, 0.5);
    this.barra = escena.add.rectangle(BARRA.x, BARRA.y, BARRA.ancho, BARRA.alto).setOrigin(0, 0.5);
    this.estado = texto(escena, BARRA.x, 680, '', 26).setOrigin(0, 0.5);
  }

  actualizar(): void {
    const valor = this.estuche.contaminacion;
    if (valor === this.mostrada) return;
    this.mostrada = valor;
    const estado = estadoDe(valor);
    const color = COLOR.estado[estado];
    this.barra.setFillStyle(color).setScale(valor / CONTAMINACION.max, 1);
    this.estado.setText(`${mostrar(valor)} / 100   ${NOMBRE_ESTADO[estado]}`);
    for (const f of this.fondos) f.setFillStyle(color, 0.3);
  }
}
