# Contacto

Lleva los lentes de cada paciente entre sus ojos y su estuche sin que los microbios los ensucien.
Los pacientes (personas, perros y gatos) tienen un lugar fijo en el mapa. El día 1 hay uno y cada día llega otro, hasta 16. Cada uno pide una sola cosa por día: guardar sus lentes, devolvérselos o que lo curen. Para dormir hay que completar todas las tareas.
Quien duerme con un lente sucio puede amanecer con una infección: desde 50 de contaminación es segura, y mientras más sucio, más grave. La solución para limpiar es escasa: se prepara una al día y rinde según cuántos pacientes haya.
Para curar una infección, caza a los microbios que sueltan los químicos de su receta y mézclalos en el laboratorio de Boris.
Se pierde si un lente o un estuche llega a 100 de contaminación o si la gotita se queda sin vida.

## Ejecutar

Necesita Python 3.10 o superior.

    python3 -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    python main.py

- `python main.py --semilla 7` repite siempre la misma partida.
- `python main.py --debug` muestra colisiones. F1 y F2: contaminación del primer estuche. F3: día siguiente. F4: enferma a alguien que tenga puestos sus lentes y luego lo empeora.

## Cambiar la dificultad

En el juego: **Configuraciones**, en el menú (O), en la sala del cooperativo (O) o en la pausa (P y luego C). Cada dificultad tiene sus propios valores. Casi todos se notan al instante;
la pantalla avisa cuáles esperan al próximo día. Al cerrarla se guardan en `parametros.py`. En cooperativo solo las cambia quien creó la partida.

También se puede editar `parametros.py` y volver a abrir el juego. Ahí se elige además cuántos pacientes son perros o gatos (`MASCOTAS`).

## Cooperativo en la misma red (de 2 a 5 jugadores)

1. Todos necesitan la misma versión del juego y estar en la misma red wifi.
2. Uno elige **Cooperativo > Crear partida**. La sala muestra una dirección, como `192.168.0.12`.
3. Los demás eligen **Cooperativo**, escriben esa dirección y pulsan **Unirse**. Quien creó la partida elige la dificultad y empieza.

- Para probarlo en un solo computador, abre el juego dos veces y deja vacía la dirección. Desde la terminal: `python main.py --crear --nombre Lía` y `python main.py --unirse 127.0.0.1 --nombre Max`.
- Si nadie logra entrar, permite las conexiones entrantes de Python en el cortafuegos de quien creó la partida (puerto TCP 50777). Algunas redes de universidades o cafés no dejan que los computadores se vean entre sí.
- Tareas, solución, estante y mesa son de todos. Vida, estamina, inventario y lente son de cada uno. Con G se le pasa lo elegido a un compañero cercano.
- Una gotita sin vida cae y espera a que la revivan: hay que mantener E a su lado. Si nadie llega a tiempo, queda fuera hasta que un compañero gaste una vida en ella desde el cofre del laboratorio (`revive_al_dormir=True` la trae gratis al otro día); su lente regresa a su lugar y lo que llevaba queda en el suelo. Se pierde solo si caen todas.
- El juego no se detiene por menús ni pausas. T vota por dormir: hace falta que voten todos los que siguen en pie.
- P y luego X abandona la partida. Se puede volver a entrar a una ya empezada.
- Espera para revivir, vida al levantarse y microbios extra por jugador: sección «Cooperativo» de cada dificultad en `parametros.py`. Se usan los de quien crea la partida.

## Controles

- Moverse: WASD o flechas.
- Disparar: apuntar con el mouse y clic izquierdo o la barra espaciadora (se pueden mantener). No se puede con un lente en la mano ni desde una zona segura (los círculos y el laboratorio).
- Vidas: los microbios muertos dejan mucina. Tres mucinas en la mesa de trabajo hacen una vida: R la usa y E la guarda o la saca del cofre del laboratorio, que es de todos.
- Correr: mantener Shift. Gasta estamina, que se recupera al dejar de correr.
- Tomar y dejar lentes: E o Enter (también espacio, en las zonas seguras o con un lente en la mano).
- Limpiar en un lavamanos: mantener Q. Con un lente en la mano limpia el lente; sin él, el estuche de ese lavamanos.
- Inventario: las cosas iguales comparten espacio. 1 a 8 o clic para elegir; R u otro clic para usar; G o arrastrar afuera para dar a un compañero cercano o soltar. Lo que quede en el suelo se pierde al dormir.
- Laboratorio: E en la mesa de trabajo, o al hablar con Boris, abre la mezcla. Pon de tres a cinco químicos en la mezcla (clic, arrastrar o 1 a 8) y pulsa E. Q vacía la mezcla, G guarda todo en el estante y Tab muestra el recetario. Si aciertas, Boris la prepara recorriendo el laboratorio; se recoge en la mesa.
- Tab: tareas del día con su estado, pacientes, enfermedades con sus tratamientos, recetas, y qué suelta cada microbio. Se desliza con la rueda, W y S o la barra.
- M: mapa con los ojos y el estuche de cada paciente. Un clic en un paciente muestra su camino; queda marcado en el minimapa.
- Dormir, solo con todas las tareas del día completas: mantener T. En cooperativo se pulsa una vez y cada jugador cuenta una sola vez. Algunos pacientes llaman recién durante el día.
- Las acciones también tienen botón para el mouse, que funciona en las zonas seguras o con un lente en la mano; en el resto del mapa, el clic siempre dispara (menos sobre el inventario).
- P: pausa. Desde ahí, C abre las configuraciones y X vuelve al menú. F: pantalla completa.

## Desarrollar

- Pruebas: `python -m unittest pruebas.test_nucleo pruebas.test_red`
- Red: `juego/red/`. Sube `VERSION` en `canal.py` si cambia lo que se envía.
- Recorrido completo con capturas en `capturas/`: `python -m herramientas.capturas`
- Equilibrio: las dificultades están en `parametros.py`; los demás números, en `juego/balance.py`.
- Parámetro nuevo: en `parametros.py` (las tres dificultades) y en `Dificultad`, de `balance.py`. Aparece solo en las configuraciones, con su comentario como explicación.
- Mapa: salas, pasillos y puestos en `juego/nucleo/mapa.py`.
- Microbio nuevo: datos en `balance.py`, ataque en `nucleo/enemigos.py` y dibujo en `arte/bacterias.py`.
- Químicos, recetas, enfermedades y qué suelta cada microbio (`BOTIN`): `juego/nucleo/medicina.py`; cómo se ven, en `juego/arte/sintomas.py`.
- Arte: `juego/arte/` (paleta, escenario, bacterias, objetos y ojo gigante).
- Caras y dedos: son imágenes en `juego/arte/imagenes/`. Se rehacen con `python herramientas/generar_caras.py`, que necesita `numpy` y `Pillow` (el juego no los necesita). `--previa` hace una prueba rápida; `--dedos`, solo los dedos; `--caras`, todo menos los primeros planos, que son lo más lento.
