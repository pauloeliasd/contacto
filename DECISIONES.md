# Decisiones

## Rediseño: mapa con cámara (24-12-2026)
- El juego se hace en **pygame**, con pixel art. El primer prototipo web queda en `prototipo_web/`.
- Vista desde arriba con cámara que sigue al jugador. Mapa fijo de nueve salas; ojos y estuches están en salas distintas y nunca se ven juntos.
- **Jugador:** una gotita que lleva el lente en alto; sin lente es más rápida. Solo se lleva un lente a la vez.
- **Una sola jornada por día.** Guardar y devolver ocurren juntos, para aprovechar la ida y la vuelta. Reemplaza las fases separadas de mañana y noche.
- **Plazos:** cada persona da dos días para atenderla (por ejemplo, 4-5). El último día la tarea es urgente. El día termina al dormir, si no quedan urgentes.
- Dejar un lente puesto hasta mañana lo ensucia 10.
- **Destino incorrecto:** ensucia 5, corta la racha y empuja, pero el lente sigue en la mano. Devolverlo al origen sería cruzar todo el mapa.
- **Máximo 6 personas** en lugar de 8, por el tamaño del mapa.
- **Santuarios:** alfombra redonda ante ojos y estuches donde nada toca a la gotita.
- Una persona queda atendida cuando sus ojos quedan vacíos o completos, aunque se haya usado un lente equivalente de otra.

## Baño, caras y límite del lente (25-12-2026)
- La estética oscura se reemplaza por un **baño luminoso**: blanco, celeste y azul claro. Los ojos están en espejos, los estuches en lavamanos.
- **Límite del lente: 60.** Si un golpe o un destino incorrecto lo lleva a 60, se pierde la partida. Con aviso desde 42.
- Lo que ocurre fuera de la acción (la noche, dormir con lentes o una ausencia) deja el lente como máximo en 59, para que nadie pierda sin verlo venir.
- El ojo se irrita desde 40 (antes 50), para que siga ocurriendo por debajo del límite.
- **Caras:** seis personas modeladas en 3D con código propio y pasadas a píxeles. No representan a nadie real.

## Dificultad, vida y jefes (25-12-2026)
- **Sin lámpara ni pantalla de limpieza.** Se limpia en vivo en cualquier lavamanos con el frasco. El día termina manteniendo el botón de dormir, para no cortarlo sin querer.
- **Frasco:** empieza vacío, solo se llena recogiendo y conserva lo que sobra de un día a otro (tope de 100 ml).
- **Vida de la gotita:** 100, se conserva entre días y solo sube con vidas preparadas en el laboratorio. Con un lente en alto, el lente recibe el golpe entero y la gotita el 40 %.
- **Dificultad:** cambia daño, velocidad y cantidad de microbios, frascos, ml por frasco, cuánto cura cada vida y cada cuánto vienen jefes.
- **Ritmo:** cada día los microbios van un 5 % más rápido y la gotita un 3,5 %, con topes de 1,7 y 1,45.
- **Jefes:** no se pueden vencer, se burlan. Tras golpear se detienen un momento, y se alejan si la gotita está en una zona segura. Desde el día 10 vienen de a dos.
  - Gran Estreptococo: recorre el rastro del jugador; un círculo lo enreda. Su cola no hiere.
  - Acanthamoeba: más rápida que la gotita con lente; si la encaras se encierra en un quiste inofensivo (ver «Quiste de la ameba»).
  - Superfago: salta sobre todo y lanza una onda que los obstáculos detienen y que tiene una abertura.

## Microbios
- Reemplazan a los de la especificación: estreptococo, estafilococo, Helicobacter, Aggregatibacter y bacteriófago. El bacteriófago es un virus, no una bacteria.
- Las referencias (Isaac) guían el estilo. Todos los dibujos son originales y se generan por código.
- Se mantiene "sin sangre ni heridas".

## Estamina, tareas obligatorias, parámetros y mascotas (25-12-2026)
- **Tareas obligatorias:** no se puede dormir con tareas pendientes ni con un lente en la mano. Reemplaza los plazos de dos días y las tareas urgentes.
- **Estamina:** Shift permite correr. Con los valores iniciales, la gotita corriendo con un lente supera a cualquier jefe, en cualquier día. Al agotarse hay que recuperar un 30 % para volver a correr.
- **`parametros.py`** reúne lo que cambia con la dificultad. Al abrir, el juego revisa los valores y dice cuál corregir.
- **Perros y gatos:** son pacientes con lentes, alternados con las personas. Usan los mismos lugares y escenas.

## Laboratorio, inventario y enfermedades (25-12-2026)
- **Ya no aparecen frascos de solución.** Aparecen químicos; Boris los convierte en solución o colirios en un laboratorio donde no entra ningún microbio.
- **Pensado para cooperativo:** lo entregado a Boris queda en su mesa, que es de todos. `Mundo.companeros` ya permite dar ítems a alguien cercano; hoy está vacía.
- **Químicos del día:** primero los que faltan para tratar a los enfermos; después, los de la solución; el resto, al azar.
- **Contagio sin azar:** cada paciente acumula la contaminación de los lentes que recibe (bajo 6 no cuenta). Al llegar al límite, enferma del tipo de microbio que más recibió.
- **Origen:** golpes, bacteriana; ameba jefe y ducha con lentes, ameba; moho del estuche, hongos.
- **Cuatro niveles.** Una dosis baja dos. Si pasa el plazo en estado crítico, se pierde la partida.
- Los pacientes siempre están en su espejo, aunque no pidan nada, para poder tratarlos.
- Se levanta la regla "sin sangre ni heridas": las enfermedades se muestran grotescas, en tono de caricatura.

### Qué es real y qué se simplificó
- Solución: PHMB, tampón de borato y cloruro de sodio son componentes habituales (patente US 6482781). Se omiten EDTA y surfactantes.
- Bacteriana: la causa más común con lentes, a menudo *Pseudomonas*, y la más rápida (PMC6095396, webeye.ophth.uiowa.edu caso 171). Fluoroquinolonas como ciprofloxacino; su colirio lleva EDTA y benzalconio (monografía CILOXAN).
- Ameba: PHMB o clorhexidina (PMC9542356). El anillo en la córnea es un signo tardío típico (eyewiki.aao.org/Acanthamoeba_Keratitis).
- Hongos: natamicina para hongos filamentosos, con benzalconio como conservante (etiqueta NATACYN). Bordes plumosos, lesiones satélite y curso más lento.
- También hay casos descritos de *Acanthamoeba* en gatos y perros. Setas, amebas gigantes, plazos en días y dosis son invención del juego.

## Mesa de trabajo y nuevo Boris (25-12-2026)
- **El jugador prepara los medicamentos.** Boris ya no lo hace: acompaña y comenta. La mesa no dice qué falta; la guía es el recetario.
- Una mezcla equivocada no gasta químicos. El orden no importa.
- La mesa (estante, mezcla y resultado) es compartida, pensando en el cooperativo.
- **Boris** deja de ser grotesco: se redibuja en pixel art según la imagen de referencia (pelo negro, barba, sonrisa, polerón malva y un cuadro en la mano). Reemplaza al modelo 3D.

## Boris vive en el laboratorio (25-12-2026)
- **Boris es un personaje del mundo** (`juego/nucleo/boris.py`): pasea entre sus muebles, se detiene a conversar y ocupa lugar. Si va apurado aparta a la gotita; nunca se traba con ella.
- **Preparar toma un recorrido:** armario, mortero, alambique y mesa. El trabajo solo avanza cuando está en el aparato, así que `segundos_mezcla` no incluye la caminata (unos 5 s).
- Al acertar una mezcla se cierra el menú para poder verlo.
- `MUEBLES` en `mapa.py` define dónde está cada mueble, qué ocupa y dónde se para Boris. El armario muestra lo que hay en el estante compartido.

## Cooperativo en red local (25-12-2026)
- **El computador de quien crea la partida simula todo.** Los invitados envían controles y órdenes, y reciben 30 fotos del mundo por segundo. Para pasar a código de sala o Steam solo cambia `juego/red/canal.py` y cómo se conecta.
- **Fluidez:** ver «Red más fluida».
- **`Jugador`** guarda lo de cada uno. `Partida` y `Mundo` aplican las reglas a nombre de `activo`; `with partida.turno(j)` cambia de jugador. En solitario las reglas son las mismas de antes.
- **Los 30 segundos** son el plazo para revivir. La cuenta se detiene mientras alguien ayuda; soltar la tecla reinicia el avance, y dos ayudantes tardan la mitad.
- **Nada indispensable se pierde** al caer o desconectarse: el lente vuelve a su hueco y los ítems quedan en el suelo.
- **Seguridad:** por la red solo viajan datos (JSON), nunca código. El anfitrión revisa cada orden y desconecta a quien envía algo sin sentido. No hay cifrado ni contraseña: es para redes de confianza.
- Máximo 5 jugadores; el equilibrio se pensó para 2 y falta ajustarlo jugando.

## Disparos, cofre de vidas y más tareas (25-12-2026)
- **Dos oficios.** Con un lente no se dispara; sin él, sí, salvo en las zonas seguras: donde no te pueden herir, tampoco hieres. Uno puede ocuparse de los lentes y otro de juntar mucina y químicos. En solitario se alternan.
- **Las vidas ya no aparecen en el mapa.** Los microbios dejan mucina (la proteína real que da cuerpo a la lágrima); tres hacen una vida en la mesa. Se usa con R o se deja en el cofre compartido.
- **Cada microbio muerto se reemplaza** tras `segundos_reaparecer`: el mapa no queda vacío ni sin mucina. Los jefes también mueren, con muchos más disparos, y no vuelven ese día. Sueltan `mucinas_por_jefe`.
- **Los pedidos llegan durante el día** (`tareas_*`): un mismo paciente puede guardar sus lentes y pedirlos de vuelta más tarde. Si no hay nada pendiente, el próximo se apura.
- **El lente se ensucia más:** por golpe y también solo, al llevarlo fuera de zonas seguras (hasta 36, nunca basta para perder). Para compensar, su límite subió de 60 a 80. Sin limpiarlo, un paciente enferma en pocas visitas.
- **Dormir no revive.** Quien quedó fuera vuelve si alguien gasta una vida en el cofre. No se puede dormir mientras alguien espera que lo revivan, y el voto es uno por persona y por fase: antes, la segunda T contaba como «seguir al día siguiente». Si quien faltaba por votar se desconecta o queda fuera, el día termina con los votos que ya hay. Si en la noche se van todos los que seguían en pie, el resto se levanta gratis para no dejar la partida sin jugadores.

## Red más fluida (25-12-2026)
- **Cada computador mueve su propia gotita** y el anfitrión solo revisa que sea posible. Antes el anfitrión recalculaba el camino y corregía al invitado: con una red irregular se sentía como frenadas. Es menos estricto contra trampas, aceptable entre amigos.
- **Lo ajeno se ve con un margen** de unas décimas como máximo, que crece solo si la red se vuelve irregular, para que se mueva parejo.
- **Se envía solo lo que cambió**, y de los microbios solo los cercanos. Si la red se atasca se saltan fotos en vez de acumularse (`EN_CAMINO`).
- El invitado ve la demora y sus cuadros por segundo bajo el minimapa.
- `VERSION` pasó a 2: todos necesitan la copia nueva.

## Mapa grande, infecciones y microbios más listos (26-12-2026)
Reemplaza lo anterior donde no coincida.
- **Mapa tres veces más grande**, de 24 salas y el laboratorio al centro. Los 16 pacientes están siempre, cada uno con un lugar fijo para sus ojos y otro para su estuche. Los que llaman primero viven más cerca.
- **Una tarea por paciente y día.** Llaman los que llevan más tiempo sin pedir nada. Con los días llaman más y más lejos.
- **Los lentes solo se ensucian por un golpe** o por un estuche ya contaminado. Se quitó la suciedad por llevarlos, por la ausencia, por equivocarse de lado y la que crecía de noche en estuches limpios.
- **Infección inmediata:** poner un lente con `contagio_minimo` o más infecta el ojo. El microbio que golpeó el lente decide la enfermedad; la gravedad es al azar. Ese día no puede usar lentes, así que vuelven a su estuche y queda la tarea de curarlo.
- **Empeora por tiempo, no por días** (`segundos_empeorar`): como no se puede dormir sin curar a todos, un plazo en días no serviría.
- **Los químicos salen de los microbios** (`BOTIN`), no del suelo. Los graves piden un colirio fuerte de cinco químicos y más dosis.
- **Nunca falta quien suelte un químico:** si hace falta, su microbio aparece cerca aunque sea de un día posterior.
- **Inteligencia sin más fuerza ni vida:** esquivan, rodean, se avisan, apuntan hacia donde vas, se retiran una vez al estar malheridos, encuentran el camino por las puertas y no esperan pegados a la salida de una zona segura. Mientras preparan un ataque no esquivan: es el momento de dispararles.
- **Todo microbio deja algo al morir:** mucina, un químico o ambos.
- **Menos mucina** que antes, para que juntar vidas cueste más.
- **Conjuntivitis:** polimixina B, que se usa junto con trimetoprima en colirios para la conjuntivitis bacteriana; su etiqueta indica no usar lentes durante la infección (DailyMed 71900075). Aquí se omite la trimetoprima.
- **Queratitis viral:** ganciclovir en gel, con benzalconio, para la úlcera con forma de ramas del herpes (etiqueta ZIRGAN). Que la contagie un bacteriófago es invención: en la realidad solo infectan bacterias.
- **Quiste de la ameba:** antes duraba mientras la miraras y se la podía matar ahí sin riesgo. Ahora dura `segundos_quiste`, los disparos le rebotan y no puede repetirlo hasta `segundos_sin_quiste`: solo se la hiere mientras persigue. Los quistes reales también resisten mucho más que la ameba activa.

## Un paciente nuevo por día y solución escasa (26-12-2026)
Reemplaza lo anterior donde no coincida.
- **Pacientes:** el día 1 hay uno y cada día llega otro (`pacientes_*`). Todos piden una cosa, y solo una, cada día. En cooperativo ya no hay tareas extra: hay más microbios.
- **Ciclo:** guardar, devolver y, si el lente infectó el ojo, curar al día siguiente; después vuelve a guardar. Nunca hay doble tarea.
- **Al infectarse se desechan los lentes, y al curarse estrena lentes y estuche.** Es lo que se recomienda en la realidad, y evita que un estuche sucio lo infecte sin fin.
- **Riesgo** según el lente más sucio de los dos: hasta `umbral_infeccion` crece en proporción, hasta `probabilidad_infeccion`, y siempre es leve. Desde el umbral es seguro, y cada uno de los tres niveles siguientes se suma con una probabilidad que va de 0 a `probabilidad_agravar`. Se muestra al limpiar y al entregar el lente.
- **Límite del lente: de 80 a 100**, para que el porcentaje cubra toda la escala.
- **Curar no tiene plazo.** Se quitó `segundos_empeorar` y la derrota por atención tardía.
- **Solución racionada:** `soluciones_por_dia` preparaciones, cada una de `ml_por_tarea` por paciente. Rinde según el día en que se prepara, para que no convenga guardarla sin usar.
- **El Gran Estreptococo ya no se enreda** ni se detiene al cruzar su cola.
- `VERSION` pasó a 6.

## Solo ensucian los golpes (26-12-2026)
Reemplaza lo anterior donde no coincida.
- **Guardar, sacar y volver a guardar no suma nada.** Antes el estuche recibía de nuevo toda la suciedad del lente cada vez. Ahora el lente recuerda cuánto ya traspasó.
- **Nada crece de noche**, ni estuches ni lentes, así que ya no se pierde al dormir ni hace falta el aviso «Mañana». Un lente sucio que duerme en un estuche sucio solo cambia el tipo de infección, a hongos (`MOHO`).
- `VERSION` pasó a 7.
