import Phaser from 'phaser';
import { COLOR, FUENTE } from '../config/layout.ts';

/** El tamaño mínimo es 24: en un celular la pantalla base se reduce cerca de la mitad. */
export function texto(
  escena: Phaser.Scene, x: number, y: number, contenido: string, tamano = 24, color: string = COLOR.texto,
): Phaser.GameObjects.Text {
  return escena.add.text(x, y, contenido, {
    fontFamily: FUENTE, fontSize: `${tamano}px`, color, align: 'center', lineSpacing: 6,
  }).setOrigin(0.5);
}

export function boton(
  escena: Phaser.Scene, x: number, y: number, contenido: string, alPulsar: () => void,
): void {
  const fondo = escena.add.rectangle(x, y, 340, 84, COLOR.acento)
    .setRounded(24)
    .setStrokeStyle(5, COLOR.borde)
    .setInteractive({ useHandCursor: true });
  texto(escena, x, y, contenido, 34, COLOR.textoOscuro).setFontStyle('bold');
  fondo.once(Phaser.Input.Events.GAMEOBJECT_POINTER_UP, alPulsar);
}
