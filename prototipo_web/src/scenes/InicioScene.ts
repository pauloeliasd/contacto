import Phaser from 'phaser';
import { COLOR, PANTALLA } from '../config/layout.ts';
import { Partida } from '../core/partida.ts';
import { nuevaSemilla } from './opciones.ts';
import { boton, texto } from './ui.ts';

export class InicioScene extends Phaser.Scene {
  constructor() {
    super('Inicio');
  }

  create(): void {
    const cx = PANTALLA.ancho / 2;
    texto(this, cx, 170, 'CONTACTO', 104).setFontStyle('bold');
    texto(this, cx, 265, 'Prototipo', 28, COLOR.textoSuave);
    texto(this, cx, 385, 'Arrastra cada lente hasta su estuche sin tocar los microbios.\n'
      + 'Va cruzado: ojo derecho al compartimento I, ojo izquierdo al D.', 30);
    boton(this, cx, 540, 'Jugar', () => {
      const partida = new Partida(nuevaSemilla());
      partida.empezarNoche();
      this.scene.start('Noche', { partida });
    });
  }
}
