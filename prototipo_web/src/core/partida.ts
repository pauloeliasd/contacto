import { RECETA } from '../config/balance.ts';
import { Azar } from './azar.ts';
import { mostrar, pasarNoche, perdido } from './contaminacion.ts';
import { ojoPara } from './emparejamiento.ts';
import { transicion, type Fase } from './estados.ts';
import { LADOS, type Compartimento, type Estuche, type Lado, type Lente, type Receta } from './tipos.ts';

const NOMBRES = ['Ana', 'Bruno', 'Carla', 'Diego', 'Elena', 'Félix', 'Gina', 'Hugo'] as const;

export interface ResumenNoche { alGuardar: number; manana: number; toques: number }

function crearReceta(azar: Azar): Receta {
  const pasos = Math.round((RECETA.esferaMax - RECETA.esferaMin) / RECETA.esferaPaso);
  return { esfera: -(RECETA.esferaMin + azar.entero(0, pasos) * RECETA.esferaPaso), cilindro: 0, eje: null };
}

/** Una partida del prototipo: una persona y un estuche que se repiten cada noche. */
export class Partida {
  readonly semilla: number;
  readonly azar: Azar;
  readonly nombre: string;
  readonly estuche: Estuche;
  fase: Fase = 'inicio';
  dia = 0;
  lentes: Lente[] = [];
  /** Toques de la noche en curso. */
  toques = 0;
  resumen: ResumenNoche | null = null;
  causaDerrota: string | null = null;
  private readonly recetas: Record<Lado, Receta>;

  constructor(semilla: number) {
    this.semilla = semilla;
    this.azar = new Azar(semilla);
    this.nombre = this.azar.elegir(NOMBRES);
    const derecho = crearReceta(this.azar);
    let izquierdo = crearReceta(this.azar);
    while (izquierdo.esfera === derecho.esfera) izquierdo = crearReceta(this.azar);
    this.recetas = { derecho, izquierdo };
    const compartimento = (lado: Lado): Compartimento => ({ lado, receta: this.recetas[ojoPara(lado)], lente: null });
    this.estuche = {
      dueno: this.nombre,
      contaminacion: 0,
      compartimentos: { izquierdo: compartimento('izquierdo'), derecho: compartimento('derecho') },
    };
  }

  /** En el prototipo la persona llega cada noche con lentes nuevos y limpios. */
  empezarNoche(): void {
    this.fase = transicion(this.fase, 'noche');
    this.dia += 1;
    this.toques = 0;
    this.resumen = null;
    this.estuche.compartimentos.izquierdo.lente = null;
    this.estuche.compartimentos.derecho.lente = null;
    this.lentes = LADOS.map((ojo, i) => ({
      id: this.dia * LADOS.length + i,
      ojo,
      receta: this.recetas[ojo],
      contaminacion: 0,
    }));
  }

  /** Cierra la noche con ambos lentes guardados. Puede terminar en resumen o en derrota. */
  terminarNoche(): void {
    const alGuardar = this.estuche.contaminacion;
    pasarNoche(this.estuche);
    if (perdido(this.estuche)) {
      this.perder(`Tenía ${mostrar(alGuardar)} al guardar los lentes y los microbios crecieron durante la noche.`);
      return;
    }
    this.resumen = { alGuardar, manana: this.estuche.contaminacion, toques: this.toques };
    this.fase = transicion(this.fase, 'resumen');
  }

  perder(causa: string): void {
    this.causaDerrota = causa;
    this.fase = transicion(this.fase, 'derrota');
  }
}
