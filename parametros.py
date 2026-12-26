"""PARÁMETROS DEL JUEGO: se cambian desde el juego (Configuraciones, en el menú o en la pausa) o editando este archivo.

Desde el juego los cambios se notan al instante y se guardan aquí solos. Si editas el archivo, vuelve a abrir el juego.
Cada dificultad tiene su propio bloque con los mismos parámetros. Tienen que quedar tres dificultades.
Los decimales van con punto (1.5). Si algo queda mal escrito, el juego avisa qué corregir al abrir.
"""

DIFICULTADES = {
    "Fácil": dict(
        descripcion="Microbios débiles, muchos químicos",
        # --- Mobs: cantidad ---
        mobs_dia_1=18,             # cuántos hay al empezar el día 1
        mobs_por_dia=2,          # cuántos se suman cada día (en días con jefe hay un 30 % menos)
        mobs_maximo=40,            # nunca empieza un día con más que esto
        mobs_extra=8,              # cuántos más pueden ir llegando durante el día, uno cada 15 s
        # --- Mobs: rapidez y daño (1.0 = normal, 2.0 = el doble) ---
        rapidez_mobs=0.9,
        rapidez_jefes=0.9,
        rapidez_por_dia=0.05,      # cuánto aceleran mobs y jefes cada día (0.05 = 5 %)
        dano=0.7,
        # --- Inteligencia de los mobs ---
        esquivar=0.25,             # de 0 a 1: con qué frecuencia esquivan un disparo que viene hacia ellos
        segundos_entre_esquives=1.6,  # cuánto tardan en poder esquivar otra vez
        rodear=0.4,                # de 0 a 1: 0 = vienen todos de frente, 1 = se reparten para rodearte
        alarma=120,                # a qué distancia (en píxeles) avisan a los demás cuando te ven o los hieren
        punteria=0.3,              # de 0 a 1: cuánto se adelantan a tu movimiento al atacar
        huir=0.0,                  # de 0 a 1: con qué frecuencia un mob malherido se retira una vez a cubrirse
        # --- Disparos ---
        disparos_para_matar=3,     # disparos que aguanta un mob
        disparos_para_jefe=30,     # disparos que aguanta un jefe
        disparos_por_segundo=6.5,  # rapidez al mantener el clic
        probabilidad_mucina=0.5,   # de 0 a 1: con qué frecuencia un mob muerto deja mucina (3 mucinas = 1 vida)
        mucinas_por_jefe=12,       # mucinas que suelta un jefe al morir (12 = 4 vidas)
        probabilidad_quimico=0.9,  # de 0 a 1: con qué frecuencia un mob que dejó mucina deja también un químico (sin mucina, siempre deja uno)
        quimicos_por_jefe=12,      # químicos que suelta un jefe al morir
        segundos_reaparecer=22,    # cuánto tarda en llegar un mob nuevo por cada uno que muere
        # --- Pacientes y tareas ---
        pacientes_dia_1=1,         # pacientes con que empieza el juego; cada uno pide una sola tarea al día
        pacientes_por_dia=1,       # cuántos pacientes nuevos llegan cada día (0.5 = uno cada dos días)
        pacientes_maximo=16,       # nunca hay más pacientes que esto (caben 16)
        tareas_sorpresa=0.2,       # parte de las tareas que llega durante el día en vez de estar desde el comienzo (0 a 1)
        segundos_entre_tareas=16,  # cada cuánto llega una tarea sorpresa
        # --- Jefes ---
        jefe_desde=4,              # primer día con jefe
        jefe_cada=3,               # cada cuántos días vuelve uno
        segundos_quiste=2.5,       # cuánto se encierra la ameba si la encaras; los disparos le rebotan (0 = nunca)
        segundos_sin_quiste=5,     # cuánto tarda en poder encerrarse otra vez: mientras tanto te persigue y se la puede herir
        # --- Laboratorio e inventario ---
        ml_por_tarea=8,            # ml que rinde cada solución por cada paciente que pide algo ese día
        soluciones_por_dia=1,      # cuántas soluciones se pueden preparar al día
        capacidad_solucion=130,    # ml que caben en la botella de la esquina
        espacios_inventario=8,     # espacios que lleva la gotita (de 3 a 8)
        cosas_por_espacio=4,       # cuántas cosas iguales caben en cada espacio
        segundos_mezcla=2.0,       # segundos que Boris trabaja en cada mezcla (además camina unos 5)
        # --- Suciedad e infecciones ---
        suciedad_por_golpe=1.2,    # cuánto ensucia cada golpe al lente (1.0 = normal, 2.0 = el doble)
        umbral_infeccion=50,       # con esta contaminación o más, el lente siempre infecta al día siguiente
        probabilidad_infeccion=0.4, # de 0 a 1: riesgo de infección leve justo antes del umbral; con menos contaminación baja hasta 0
        probabilidad_agravar=0.5,  # de 0 a 1: riesgo de subir cada nivel de gravedad con el lente al 100 %; en el umbral es 0
        # --- Enfermedades: dosis para curar un caso leve ---
        dosis_conjuntivitis=1,
        dosis_bacteria=1,
        dosis_virus=1,
        dosis_ameba=1,
        dosis_hongo=1,
        dosis_por_gravedad=0.3,    # dosis que se suman por cada nivel de gravedad (leve, moderada, grave, crítica)
        # --- Vida (la gotita tiene 100) ---
        puntos_por_vida=40,        # vida que entrega cada vida preparada en el laboratorio
        capacidad_cofre=10,        # vidas que caben en el cofre compartido del laboratorio
        # --- Estamina (correr con Shift) ---
        estamina_segundos=3.0,     # cuánto se puede correr con la barra llena
        estamina_recarga=5.0,      # segundos que tarda en llenarse desde cero
        estamina_rapidez=1.6,      # velocidad al correr (1.6 = 60 % más rápido)
        # --- Cooperativo ---
        segundos_para_revivir=30,  # cuánto espera una gotita caída a que la revivan; después queda fuera
        segundos_reviviendo=3.0,   # cuánto hay que mantener E a su lado (entre dos se tarda la mitad)
        vida_al_revivir=50,        # vida con que se levanta (de 1 a 100)
        mobs_por_companero=0.3,    # cuántos microbios más por cada jugador extra (0.3 = 30 %)
        revive_al_dormir=False,    # True: quien no fue revivido vuelve gratis al otro día. False: cuesta una vida del cofre
    ),
    "Normal": dict(
        descripcion="Un reto equilibrado",
        # --- Mobs: cantidad ---
        mobs_dia_1=22,
        mobs_por_dia=2.5,
        mobs_maximo=48,
        mobs_extra=8,
        # --- Mobs: rapidez y daño ---
        rapidez_mobs=1.0,
        rapidez_jefes=1.0,
        rapidez_por_dia=0.05,
        dano=0.9,
        # --- Inteligencia de los mobs ---
        esquivar=0.5,
        segundos_entre_esquives=1.1,
        rodear=0.7,
        alarma=190,
        punteria=0.7,
        huir=0.6,
        # --- Disparos ---
        disparos_para_matar=4,
        disparos_para_jefe=45,
        disparos_por_segundo=6.0,
        probabilidad_mucina=0.35,
        mucinas_por_jefe=9,
        probabilidad_quimico=0.75,
        quimicos_por_jefe=9,
        segundos_reaparecer=18,
        # --- Pacientes y tareas ---
        pacientes_dia_1=1,
        pacientes_por_dia=1,
        pacientes_maximo=16,
        tareas_sorpresa=0.25,
        segundos_entre_tareas=11,
        # --- Jefes ---
        jefe_desde=3,
        jefe_cada=2,
        segundos_quiste=2.0,
        segundos_sin_quiste=7,
        # --- Laboratorio e inventario ---
        ml_por_tarea=5,
        soluciones_por_dia=1,
        capacidad_solucion=80,
        espacios_inventario=6,
        cosas_por_espacio=3,
        segundos_mezcla=2.5,
        # --- Suciedad e infecciones ---
        suciedad_por_golpe=1.5,
        umbral_infeccion=50,
        probabilidad_infeccion=0.6,
        probabilidad_agravar=0.7,
        # --- Enfermedades: dosis para curar un caso leve ---
        dosis_conjuntivitis=1,
        dosis_bacteria=1,
        dosis_virus=1,
        dosis_ameba=1,
        dosis_hongo=1,
        dosis_por_gravedad=0.5,
        # --- Vida ---
        puntos_por_vida=30,
        capacidad_cofre=10,
        # --- Estamina ---
        estamina_segundos=2.5,
        estamina_recarga=6.0,
        estamina_rapidez=1.6,
        # --- Cooperativo ---
        segundos_para_revivir=30,
        segundos_reviviendo=3.0,
        vida_al_revivir=40,
        mobs_por_companero=0.4,
        revive_al_dormir=False,
    ),
    "Difícil": dict(
        descripcion="Microbios feroces, pocos químicos",
        # --- Mobs: cantidad ---
        mobs_dia_1=26,
        mobs_por_dia=3,
        mobs_maximo=56,
        mobs_extra=8,
        # --- Mobs: rapidez y daño ---
        rapidez_mobs=1.12,
        rapidez_jefes=1.12,
        rapidez_por_dia=0.05,
        dano=1.15,
        # --- Inteligencia de los mobs ---
        esquivar=0.75,
        segundos_entre_esquives=0.8,
        rodear=1.0,
        alarma=260,
        punteria=1.0,
        huir=0.8,
        # --- Disparos ---
        disparos_para_matar=5,
        disparos_para_jefe=60,
        disparos_por_segundo=5.5,
        probabilidad_mucina=0.25,
        mucinas_por_jefe=6,
        probabilidad_quimico=0.6,
        quimicos_por_jefe=7,
        segundos_reaparecer=14,
        # --- Pacientes y tareas ---
        pacientes_dia_1=1,
        pacientes_por_dia=1,
        pacientes_maximo=16,
        tareas_sorpresa=0.3,
        segundos_entre_tareas=7,
        # --- Jefes ---
        jefe_desde=2,
        jefe_cada=1,
        segundos_quiste=1.5,
        segundos_sin_quiste=9,
        # --- Laboratorio e inventario ---
        ml_por_tarea=3,
        soluciones_por_dia=1,
        capacidad_solucion=50,
        espacios_inventario=6,
        cosas_por_espacio=3,
        segundos_mezcla=3.0,
        # --- Suciedad e infecciones ---
        suciedad_por_golpe=1.8,
        umbral_infeccion=50,
        probabilidad_infeccion=0.8,
        probabilidad_agravar=0.9,
        # --- Enfermedades: dosis para curar un caso leve ---
        dosis_conjuntivitis=1,
        dosis_bacteria=1,
        dosis_virus=1,
        dosis_ameba=2,
        dosis_hongo=2,
        dosis_por_gravedad=0.6,
        # --- Vida ---
        puntos_por_vida=25,
        capacidad_cofre=10,
        # --- Estamina ---
        estamina_segundos=2.2,
        estamina_recarga=20.0,
        estamina_rapidez=1.6,
        # --- Cooperativo ---
        segundos_para_revivir=30,
        segundos_reviviendo=4.0,
        vida_al_revivir=30,
        mobs_por_companero=0.5,
        revive_al_dormir=False,
    ),
}

# Cuántas mascotas hay además de las 8 personas (de 0 a 8). Con 8 son 16 pacientes.
MASCOTAS = 8
