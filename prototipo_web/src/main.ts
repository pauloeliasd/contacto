import Phaser from 'phaser';
import { COLOR, PANTALLA } from './config/layout.ts';
import { InicioScene } from './scenes/InicioScene.ts';
import { NocheScene } from './scenes/NocheScene.ts';
import { ResultadoScene } from './scenes/ResultadoScene.ts';

new Phaser.Game({
  type: Phaser.AUTO,
  backgroundColor: COLOR.fondo,
  disableContextMenu: true,
  banner: false,
  scale: {
    parent: 'juego',
    mode: Phaser.Scale.FIT,
    autoCenter: Phaser.Scale.CENTER_BOTH,
    width: PANTALLA.ancho,
    height: PANTALLA.alto,
  },
  scene: [InicioScene, NocheScene, ResultadoScene],
});
