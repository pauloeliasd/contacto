import Phaser from 'phaser';
import { COLOR, PANTALLA } from '../config/layout.ts';
import { mostrar } from '../core/contaminacion.ts';
import type { Partida } from '../core/partida.ts';
import { exponer } from './opciones.ts';
import { boton, texto } from './ui.ts';

/** Resumen de la noche o derrota, según la fase de la partida. */
export class ResultadoScene extends Phaser.Scene {
  constructor() {
    super('Resultado');
  }

  create({ partida }: { partida: Partida }): void {
    exponer(partida, null);
    if (partida.fase === 'derrota') this.derrota(partida);
    else this.resumen(partida);
  }

  private resumen(partida: Partida): void {
    const r = partida.resumen;
    if (!r) throw new Error('No hay resumen de la noche');
    const cx = PANTALLA.ancho / 2;
    texto(this, cx, 130, `Noche ${partida.dia} superada`, 64).setFontStyle('bold');
    texto(this, cx, 220, r.toques === 0 ? '¡Ningún toque!' : `Toques: ${r.toques}`, 34, COLOR.textoAcento);
    texto(this, cx, 345, `Estuche de ${partida.nombre}\n`
      + `Al guardar: ${mostrar(r.alGuardar)}   →   Por la mañana: ${mostrar(r.manana)} de 100`, 34);
    texto(this, cx, 445, 'Los microbios crecen mientras todos duermen.', 26, COLOR.textoSuave);
    boton(this, cx, 570, 'Otra noche', () => {
      partida.empezarNoche();
      this.scene.start('Noche', { partida });
    });
  }

  private derrota(partida: Partida): void {
    const cx = PANTALLA.ancho / 2;
    texto(this, cx, 130, 'Estuche contaminado', 64, COLOR.textoMalo).setFontStyle('bold');
    texto(this, cx, 250, `El estuche de ${partida.nombre} llegó a 100.`, 36);
    texto(this, cx, 330, partida.causaDerrota ?? '', 28, COLOR.textoSuave).setWordWrapWidth(1000);
    texto(this, cx, 420, `Llegaste a la noche ${partida.dia}`, 34, COLOR.textoAcento);
    boton(this, cx, 560, 'Reintentar', () => this.scene.start('Inicio'));
  }
}
