import Phaser from 'phaser';
import { DESTINO, LENTE, MICROBIOS } from '../config/balance.ts';
import { COLOR, COMPARTIMENTOS, OJOS, PANTALLA, ZONA } from '../config/layout.ts';
import { Campo, type Evento } from '../core/campo.ts';
import { limitar, mostrar } from '../core/contaminacion.ts';
import { compartimentoPara, textoReceta } from '../core/emparejamiento.ts';
import type { Partida } from '../core/partida.ts';
import { LADOS } from '../core/tipos.ts';
import { EstucheVista } from '../entities/EstucheVista.ts';
import { LenteVista } from '../entities/LenteVista.ts';
import { MicrobioVista } from '../entities/MicrobioVista.ts';
import { OjoVista } from '../entities/OjoVista.ts';
import { DEBUG, exponer } from './opciones.ts';
import { texto } from './ui.ts';

const PAUSA_FINAL = 700;
const LETRA = { derecho: 'D', izquierdo: 'I' } as const;

export class NocheScene extends Phaser.Scene {
  private partida!: Partida;
  private campo!: Campo;
  private lentes: LenteVista[] = [];
  private microbios: MicrobioVista[] = [];
  private ojos: OjoVista[] = [];
  private estuche!: EstucheVista;
  private toques!: Phaser.GameObjects.Text;
  private ficha!: Phaser.GameObjects.Text;
  private guia!: Phaser.GameObjects.Arc;
  private ayuda!: Phaser.GameObjects.Text;
  private dibujoDebug: Phaser.GameObjects.Graphics | null = null;
  private dedo: Phaser.Input.Pointer | null = null;
  private tiempo = 0;

  constructor() {
    super('Noche');
  }

  create({ partida }: { partida: Partida }): void {
    this.partida = partida;
    this.campo = new Campo(partida, { zona: ZONA, ojos: OJOS, compartimentos: COMPARTIMENTOS });
    this.dedo = null;
    this.tiempo = 0;
    exponer(partida, this.campo);

    this.add.rectangle(PANTALLA.ancho / 2, ZONA.y + ZONA.alto / 2, PANTALLA.ancho, ZONA.alto + 60, COLOR.zona);
    this.add.rectangle(PANTALLA.ancho / 2, 640, PANTALLA.ancho, 160, COLOR.repisa);

    texto(this, 40, 40, `Noche ${partida.dia}`, 34).setOrigin(0, 0.5).setFontStyle('bold');
    this.toques = texto(this, 1240, 40, '', 28).setOrigin(1, 0.5);
    texto(this, PANTALLA.ancho / 2, 40, partida.nombre, 32).setFontStyle('bold');

    this.ojos = LADOS.map((lado) => {
      const { x, y } = OJOS[lado];
      texto(this, x, y - 88, `Ojo ${lado}`, 26);
      return new OjoVista(this, OJOS[lado]);
    });
    this.estuche = new EstucheVista(this, partida.estuche);
    this.guia = this.add.circle(0, 0, DESTINO.radio + 14).setStrokeStyle(6, COLOR.acento).setVisible(false);
    this.lentes = this.campo.lentes.map((l) => new LenteVista(this, l));
    this.microbios = this.campo.microbios.map((m, i) => new MicrobioVista(this, m, i));
    this.ficha = texto(this, 40, 165, '', 30).setOrigin(0, 0.5).setAlign('left');
    this.ayuda = texto(this, 40, 640, '', 26).setOrigin(0, 0.5).setAlign('left').setWordWrapWidth(380);

    this.input.on(Phaser.Input.Events.POINTER_DOWN, this.alBajar, this);
    if (DEBUG) this.activarDebug();
  }

  override update(_: number, deltaMs: number): void {
    const dt = deltaMs / 1000;
    this.tiempo += dt;
    if (this.dedo) {
      this.apuntar(this.dedo);
      // Cubre también soltar fuera de la ventana o que el sistema cancele el toque.
      if (!this.dedo.isDown) {
        this.dedo = null;
        this.campo.soltar();
      }
    }
    this.campo.avanzar(dt);
    for (const e of this.campo.sacarEventos()) this.reaccionar(e);
    this.dibujar(dt);
  }

  private alBajar(p: Phaser.Input.Pointer): void {
    if (this.dedo || !this.campo.tomar(p.x, p.y)) return;
    this.dedo = p;
    this.apuntar(p);
  }

  private apuntar(p: Phaser.Input.Pointer): void {
    this.campo.apuntar(p.x, p.y - (p.wasTouch ? LENTE.alturaSobreDedo : 0));
  }

  private dibujar(dt: number): void {
    const { arrastrado } = this.campo;
    for (const l of this.lentes) l.actualizar(dt, this.tiempo);
    for (const m of this.microbios) m.actualizar(this.tiempo, arrastrado);
    for (const o of this.ojos) o.mirar(arrastrado);
    this.estuche.actualizar();
    this.toques.setText(`Toques: ${this.partida.toques}`);

    const tutorial = this.partida.dia === 1;
    this.guia.setVisible(tutorial && arrastrado !== null);
    if (arrastrado) {
      const { lente } = arrastrado;
      this.ficha.setText(`Lente del ojo ${lente.ojo}\nMiopía ${textoReceta(lente.receta)}\n`
        + `Contaminación ${mostrar(lente.contaminacion)}`);
      const lado = compartimentoPara(lente.ojo);
      const { x, y } = COMPARTIMENTOS[lado];
      this.guia.setPosition(x, y).setScale(1 + Math.sin(this.tiempo * 6) * 0.05);
      if (tutorial) this.ayuda.setText(`El lente del ojo ${lente.ojo} va en el compartimento ${LETRA[lado]}.`);
    } else {
      this.ficha.setText('');
      this.ayuda.setText(tutorial ? 'Toma un lente y llévalo a su estuche.' : '');
    }
    if (this.dibujoDebug) this.dibujarDebug(this.dibujoDebug);
  }

  private reaccionar(e: Evento): void {
    switch (e.tipo) {
      case 'toque':
        this.flotante(e.x, e.y, `+${e.dano}`, COLOR.textoMalo);
        this.cameras.main.shake(140, 0.006);
        break;
      case 'rechazo':
        this.flotante(e.x, e.y - 70, e.causa, COLOR.textoMalo);
        break;
      case 'guardado':
        this.flotante(e.x, e.y - 70, '¡Bien!', COLOR.textoAcento);
        break;
      case 'completa':
        this.time.delayedCall(PAUSA_FINAL, () => {
          this.partida.terminarNoche();
          this.scene.start('Resultado', { partida: this.partida });
        });
        break;
      case 'derrota':
        this.cameras.main.shake(400, 0.012);
        this.time.delayedCall(PAUSA_FINAL, () => this.scene.start('Resultado', { partida: this.partida }));
        break;
    }
  }

  private flotante(x: number, y: number, contenido: string, color: string): void {
    const t = texto(this, x, y, contenido, 38, color).setFontStyle('bold').setDepth(20)
      .setStroke(COLOR.textoOscuro, 8);
    this.tweens.add({ targets: t, y: y - 60, alpha: { from: 1, to: 0 }, duration: 1100, onComplete: () => t.destroy() });
  }

  /** Teclas de depuración: + y - cambian la contaminación del estuche. */
  private activarDebug(): void {
    this.dibujoDebug = this.add.graphics().setDepth(30);
    texto(this, 40, 90, `Semilla ${this.partida.semilla}  ·  teclas + y −`, 24, COLOR.textoSuave).setOrigin(0, 0.5);
    this.input.keyboard?.on(Phaser.Input.Keyboard.Events.ANY_KEY_DOWN, (tecla: KeyboardEvent) => {
      const cambio = tecla.key === '+' ? 20 : tecla.key === '-' ? -20 : 0;
      if (cambio === 0 || this.campo.terminado) return;
      this.partida.estuche.contaminacion = limitar(this.partida.estuche.contaminacion + cambio);
      this.campo.comprobarDerrota('La contaminación se cambió con la tecla de depuración.');
    });
  }

  private dibujarDebug(g: Phaser.GameObjects.Graphics): void {
    g.clear().lineStyle(2, 0xff00ff);
    g.strokeRect(ZONA.x, ZONA.y, ZONA.ancho, ZONA.alto);
    for (const l of this.campo.lentes) g.strokeCircle(l.x, l.y, LENTE.radioVisual * LENTE.factorColision);
    for (const d of this.campo.destinos) g.strokeCircle(d.x, d.y, DESTINO.radio + DESTINO.alcanceIman);
    for (const m of this.campo.microbios) {
      if (m.estado === 'activo') g.strokeCircle(m.x, m.y, MICROBIOS[m.tipo].radio);
    }
  }
}
