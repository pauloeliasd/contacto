"""Números internos del juego. Los que dependen de la dificultad están en parametros.py.

Distancias en píxeles del lienzo (la pantalla mide 640 x 360), tiempos en segundos, velocidades en px/s.
"""

import math
from dataclasses import dataclass, fields

import parametros

LIENZO = (640, 360)

# Regla del cruce: el ojo derecho va en el compartimento izquierdo y viceversa.
CROSSED_CASE = True

# --- Jugador ---
VELOCIDAD_LENTE = 150
# Sin lente se es una lágrima, más rápida.
VELOCIDAD_LAGRIMA = 195
# Rapidez con que se alcanza la velocidad pedida (1/s). Más bajo = más resbaloso.
ACELERACION = 13
LENTE_RADIO = 13
# Radio de colisión menor que el dibujo, a favor del jugador.
JUGADOR_RADIO = 9
INMUNIDAD = 0.8
# Empujón al recibir un golpe, y cuánto se apaga por segundo.
EMPUJON = 260
EMPUJON_FRENO = 7
# Distancia para usar un ojo o un compartimento.
ALCANCE_USO = 42

# Al agotarse la estamina, parte de la barra que hay que recuperar para volver a correr.
ESTAMINA_MINIMA = 0.3

# --- Disparos de la gotita: solo sin lente. Cuántos hacen falta está en parametros.py ---
BALA_VELOCIDAD, BALA_VIDA, BALA_RADIO = 430, 0.62, 5
# Cuánto empuja cada impacto a un microbio y cuánto se recuerda un clic una vez terminada la recarga.
BALA_EMPUJA, GATILLO = 6, 0.15

# --- Santuarios: círculos ante ojos y estuches donde nada puede tocar el lente ---
SANTUARIO = 88

# --- Vida de la gotita: no se recupera al cambiar de día ---
VIDA_MAX = 100
# Parte del golpe que recibe la gotita mientras lleva un lente (el lente recibe el golpe entero).
VIDA_CON_LENTE = 0.4
VIDA_AVISO = 30

# --- Ritmo: aumento de velocidad por cada día, y tope. El aumento de los microbios está en parametros.py ---
RITMO_MICROBIOS_TOPE = 1.7
RITMO_GOTITA, RITMO_GOTITA_TOPE = 0.035, 1.45

# --- Contaminación ---
CONTAMINACION_MAX = 100
# Fracción de la contaminación nueva del lente que pasa al estuche al guardarlo.
TRANSFERENCIA = 0.5
# Por debajo de esto, un lente no infecta.
LIMPIO = 1
# Fracción de la contaminación del estuche que cuenta como hongos en un lente sucio que pasa la noche ahí.
MOHO = 0.5
# Si un lente llega a esto, se pierde la partida. Avisa desde LENTE_AVISO.
LENTE_LIMITE = 100
LENTE_AVISO = 70
SUCIO, PELIGROSO, CRITICO = 30, 60, 85

# --- Solución de limpieza: la botella empieza vacía y se llena con lo que prepara Boris ---
# Puntos que quita 1 ml al estuche y a cada lente guardado en él.
LIMPIA_ESTUCHE = 1.0
LIMPIA_LENTE = 0.5
# Puntos que quita 1 ml al lente que se lleva en la mano.
LIMPIA_MANO = 1.5
# Velocidad al mantener presionado (ml/s).
VERTIDO = 28
# Segundos que hay que mantener el botón de dormir.
DORMIR_ESPERA = 0.6

# --- Laboratorio y entregas entre jugadores ---
ALCANCE_MESA, ALCANCE_CURAR, ALCANCE_DAR, ALCANCE_COFRE = 62, 60, 60, 44
# Boris: distancia para hablarle y a la que se detiene, su radio y su rapidez al pasear y al preparar.
ALCANCE_HABLAR, BORIS_ATIENDE, BORIS_RADIO = 40, 50, 10
BORIS_PASEA, BORIS_APURADO = 52, 150

# --- Cooperativo ---
JUGADORES_MAX = 5
# Distancia para revivir y segundos sin daño al levantarse o al entrar a un día empezado.
ALCANCE_REVIVIR, REVIVIR_INMUNIDAD = 46, 2.5
# Un enemigo cambia de presa si otra está así de más cerca (0.7 = al 70 % de la distancia).
CAMBIA_PRESA = 0.7

# --- Objetos del mapa ---
OBJETO_RADIO = 12


# --- Dificultad: los valores se cambian en parametros.py ---
@dataclass(frozen=True)
class Dificultad:
    nombre: str
    descripcion: str
    mobs_dia_1: float
    mobs_por_dia: float
    mobs_maximo: float
    mobs_extra: int
    rapidez_mobs: float
    rapidez_jefes: float
    rapidez_por_dia: float
    dano: float
    esquivar: float
    segundos_entre_esquives: float
    rodear: float
    alarma: float
    punteria: float
    huir: float
    disparos_para_matar: int
    disparos_para_jefe: int
    disparos_por_segundo: float
    probabilidad_mucina: float
    mucinas_por_jefe: int
    probabilidad_quimico: float
    quimicos_por_jefe: int
    segundos_reaparecer: float
    pacientes_dia_1: int
    pacientes_por_dia: float
    pacientes_maximo: int
    tareas_sorpresa: float
    segundos_entre_tareas: float
    jefe_desde: int
    jefe_cada: int
    segundos_quiste: float
    segundos_sin_quiste: float
    ml_por_tarea: float
    soluciones_por_dia: int
    capacidad_solucion: float
    espacios_inventario: int
    cosas_por_espacio: int
    segundos_mezcla: float
    suciedad_por_golpe: float
    umbral_infeccion: float
    probabilidad_infeccion: float
    probabilidad_agravar: float
    dosis_conjuntivitis: float
    dosis_bacteria: float
    dosis_virus: float
    dosis_ameba: float
    dosis_hongo: float
    dosis_por_gravedad: float
    puntos_por_vida: float
    capacidad_cofre: int
    estamina_segundos: float
    estamina_recarga: float
    estamina_rapidez: float
    segundos_para_revivir: float
    segundos_reviviendo: float
    vida_al_revivir: float
    mobs_por_companero: float
    revive_al_dormir: bool


# Los demás parámetros pueden ser cero.
MINIMOS = {
    "jefe_desde": 1, "jefe_cada": 1, "segundos_sin_quiste": 1, "capacidad_solucion": 1, "rapidez_mobs": 0.1, "rapidez_jefes": 0.1,
    "estamina_segundos": 0.1, "estamina_recarga": 0.1, "estamina_rapidez": 1,
    "espacios_inventario": 3, "cosas_por_espacio": 1, "umbral_infeccion": 1, "segundos_mezcla": 0.1,
    "segundos_reviviendo": 0.1, "vida_al_revivir": 1,
    "disparos_para_matar": 1, "disparos_para_jefe": 1, "disparos_por_segundo": 0.2, "pacientes_dia_1": 1, "pacientes_maximo": 1,
}
MAXIMOS = {
    "espacios_inventario": 8, "vida_al_revivir": VIDA_MAX, "disparos_por_segundo": 20, "mobs_maximo": 120, "mobs_dia_1": 120, "mobs_extra": 60,
    "cosas_por_espacio": 9, "umbral_infeccion": 100, "pacientes_dia_1": 16, "pacientes_maximo": 16, "pacientes_por_dia": 16, "soluciones_por_dia": 20, "mucinas_por_jefe": 40, "quimicos_por_jefe": 40,
    **dict.fromkeys(("probabilidad_mucina", "probabilidad_quimico", "esquivar", "rodear", "punteria", "huir", "tareas_sorpresa", "probabilidad_infeccion", "probabilidad_agravar"), 1),
}


def leer_dificultades(datos: dict) -> tuple[Dificultad, ...]:
    """Revisa parametros.py y explica en palabras simples qué hay que corregir."""
    if len(datos) != 3:
        raise SystemExit(f"parametros.py: tiene que haber 3 dificultades y hay {len(datos)}.")
    campos = {c.name: c.type for c in fields(Dificultad) if c.name != "nombre"}
    for nombre, valores in datos.items():
        for sobra in valores.keys() - campos.keys():
            raise SystemExit(f"parametros.py, {nombre}: no existe el parámetro «{sobra}».")
        for campo, tipo in campos.items():
            if campo not in valores:
                raise SystemExit(f"parametros.py, {nombre}: falta «{campo}».")
            valor, minimo = valores[campo], MINIMOS.get(campo, 0)
            if tipo is str:
                continue
            if tipo is bool:
                if type(valor) is not bool:
                    raise SystemExit(f"parametros.py, {nombre}: «{campo}» debe ser True o False, no {valor!r}.")
                continue
            if type(valor) not in ((int,) if tipo is int else (int, float)):
                raise SystemExit(f"parametros.py, {nombre}: «{campo}» debe ser un número{' entero' if tipo is int else ''}, no {valor!r}.")
            if valor > MAXIMOS.get(campo, math.inf):
                raise SystemExit(f"parametros.py, {nombre}: «{campo}» debe ser {MAXIMOS[campo]} o menos, no {valor}.")
            if not minimo <= valor < math.inf:
                raise SystemExit(f"parametros.py, {nombre}: «{campo}» debe ser {minimo} o más, no {valor}.")
    return tuple(Dificultad(nombre, **valores) for nombre, valores in datos.items())


# Una lista: las configuraciones del juego cambian sus elementos (ver ajustes.py).
DIFICULTADES = list(leer_dificultades(parametros.DIFICULTADES))

# --- Personas ---
# Caras disponibles (números de juego/arte/imagenes): personas, perros y gatos. Cada una es un paciente con su lugar fijo en el mapa.
PERSONAS, PERROS, GATOS = (0, 1, 2, 3, 4, 5, 10, 11), (6, 7, 12, 13), (8, 9, 14, 15)
MASCOTAS = parametros.MASCOTAS
if MASCOTAS not in range(9):
    raise SystemExit(f"parametros.py: MASCOTAS debe ser un número entero de 0 a 8, no {MASCOTAS!r}.")
PACIENTES = len(PERSONAS) + MASCOTAS
# Probabilidad de compartir la receta de un ojo con alguien ya conocido.
RECETA_COMPARTIDA = 0.15
ESFERA_MIN, ESFERA_MAX, ESFERA_PASO = 0.5, 6.0, 0.25
CILINDROS = (0.0, -0.75, -1.25, -1.75, -2.25)
# Desde qué paciente las recetas traen astigmatismo, se parecen entre sí y llevan eje: los últimos en llegar son los más difíciles.
CON_ASTIGMATISMO, CON_PARECIDAS, CON_EJE = 6, 9, 12

# --- Puntos ---
PUNTOS_LENTE, PUNTOS_SIN_TOQUES, PUNTOS_DIA, PUNTOS_MOB, PUNTOS_JEFE = 100, 50, 500, 10, 300
# Cada persona atendida sin errores suma esto al multiplicador, hasta el tope.
RACHA_PASO, RACHA_MAX = 0.25, 3.0


# --- Bacterias ---
@dataclass(frozen=True)
class DefMicrobio:
    nombre: str
    # Primer día en que aparece, salvo que antes haga falta un químico que solo él suelta.
    desde_dia: int
    dano: int
    radio: float
    velocidad: float
    # Distancia a la que ve al jugador y ataca.
    vision: float
    ataque: str


MICROBIOS = {
    "estreptococo": DefMicrobio("Estreptococo", 1, 8, 8, 94, 230, "Rodea y se lanza como látigo"),
    "estafilococo": DefMicrobio("Estafilococo", 1, 12, 15, 40, 230, "Racimo que estalla en gotas"),
    "helicobacter": DefMicrobio("Helicobacter", 2, 16, 10, 58, 240, "Embiste hacia donde vas a estar"),
    "agregatibacter": DefMicrobio("Aggregatibacter", 3, 14, 15, 60, 250, "Escupe charcos de biopelícula"),
    "bacteriofago": DefMicrobio("Bacteriófago", 5, 22, 13, 0, 260, "Salta encima (es un virus)"),
}

# --- Jefes: persiguen por todo el mapa. Aguantan muchos disparos: conviene burlarlos. El último texto es la pista. ---
JEFES = {
    "serpiente": DefMicrobio("Gran Estreptococo", 0, 18, 9, 154, 9999, "Sigue tus pasos sin detenerse: solo hiere su cabeza"),
    "ameba": DefMicrobio("Acanthamoeba", 0, 20, 17, 176, 9999, "Si la encaras se encierra y nada la hiere: dispárale al salir"),
    "superfago": DefMicrobio("Superfago", 0, 22, 17, 0, 9999, "Cúbrete de su onda tras un objeto o en el hueco"),
}
DEFS = {**MICROBIOS, **JEFES}
# Segundos hasta que llega, y desde qué día vienen dos a la vez.
JEFE_LLEGA, JEFES_DOBLES = 7, 10
# En un día con jefe hay menos microbios comunes.
JEFE_CANTIDAD = 0.7
# Tras golpear se detiene, para que se pueda escapar.
JEFE_PAUSA = 1.4
# Radio con que se mueve entre obstáculos, y distancia que guarda ante una zona segura.
JEFE_PASO, JEFE_ESPERA = 13, 230
# Gran Estreptococo: cuentas y separación.
SERPIENTE, SERPIENTE_PASO = 18, 15
# Acanthamoeba: a qué distancia nota tu mirada.
QUISTE_VISION = 250
# Superfago: descanso, aviso, vuelo y alcance; velocidad, alcance, grosor, daño y abertura de la onda.
MEGA_DESCANSO, MEGA_AVISO, MEGA_VUELO, MEGA_ALCANCE = 1.7, 0.6, 0.75, 210
ONDA_VELOCIDAD, ONDA_ALCANCE, ONDA_GROSOR, ONDA_DANO, ONDA_HUECO = 190, 240, 8, 14, 1.2
ONDA_RAYOS = 64

# Tiempo que siguen buscando después de perder de vista al jugador.
MEMORIA = 3.5
# Estreptococo: cuentas de la cadena, separación, giro máximo (rad/s) y ondulación.
CADENA, CADENA_PASO, CADENA_GIRO, CADENA_ONDA = 6, 12, 2.3, 0.7
# Estafilococo: descanso, aviso al hincharse y gotas por estallido.
RACIMO_DESCANSO, RACIMO_AVISO, RACIMO_GOTAS = 1.9, 0.6, 8
# Helicobacter: aviso, embestida y aturdimiento posterior.
TALADRO_AVISO, TALADRO_VELOCIDAD, TALADRO_DURACION, TALADRO_PAUSA = 0.6, 320, 0.75, 1.0
# Aggregatibacter: descanso, aviso, vuelo del escupitajo y charco.
ESCUPE_DESCANSO, ESCUPE_AVISO, ESCUPE_VUELO = 1.9, 0.5, 0.75
CHARCO_RADIO, CHARCO_VIDA, CHARCO_DANO, CHARCO_FRENO = 25, 6.0, 5, 0.5
# Bacteriófago: descanso, aviso, vuelo y alcance del salto.
SALTO_DESCANSO, SALTO_AVISO, SALTO_VUELO, SALTO_ALCANCE = 0.9, 0.4, 0.65, 150
# Gotas disparadas.
GOTA_RADIO, GOTA_VELOCIDAD, GOTA_VIDA, GOTA_DANO = 4, 118, 1.7, 6

# --- Inteligencia de los microbios. Lo que se ajusta por dificultad está en parametros.py ---
# Cuántas casillas a la redonda conocen el camino hasta su presa, y cada cuánto se reparten para rodearla.
CAMPO_ALCANCE, REPARTO_CADA = 24, 0.4
# Rodean a esta distancia y desde aquí se lanzan.
RODEO_RADIO, RODEO_CERCA = 105, 80
# Esquivan una bala que pasará cerca: desde qué distancia la notan, y cuánto dura y qué tan rápido es el salto a un lado.
ESQUIVE_VE, ESQUIVE_DURA, ESQUIVE_VELOCIDAD = 150, 0.2, 250
# Parte de su vida que pierden antes de retirarse, cuánto tiempo y qué tan rápido (veces su velocidad).
HUIDA_DESDE, HUIDA_DURA, HUIDA_RAPIDEZ = 0.6, 2.6, 1.7
# Si su presa está a salvo, esperan fuera de su vista y a esta distancia.
ACECHO = 250
# Estreptococo: desde qué distancia se lanza, cuánto avisa, cuánto dura, qué tan rápido es y cuánto descansa.
LATIGO_ALCANCE, LATIGO_AVISO, LATIGO_DURA, LATIGO_VELOCIDAD, LATIGO_DESCANSO = 120, 0.3, 0.4, 260, 2.2
# Más lejos que esto de todos los jugadores, un microbio casi no hace nada: ahorra trabajo en un mapa grande.
DORMIDO = 760

# --- Apariciones ---
AVISO = 0.6
APARICION_LEJOS = 190
# En la primera carga del día se deja más espacio alrededor del jugador.
APARICION_LEJOS_INICIO = 260
# Cada cuánto llega un microbio extra.
EXTRA_CADA = 15

# --- Simulación ---
PASO = 1 / 60
MAX_POR_CUADRO = 0.1
