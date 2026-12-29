# Design

## Mediciones

M1 Pro, con el modelo ya leído del disco. La primera generación tras arrancar tarda más.

| Voz | 60 caracteres | 300 | 500 |
|---|---|---|---|
| Piper | 0,3 s | | 1,0 s |
| Kokoro | 1,4 s | | 7,6 s |
| Supertonic | 1,3 s | | 7,4 s |
| Clonada, un audio (18 s) | 4,0 s | 12,3 s | |
| Clonada, dos audios (36 s) | 6,3 s | 15,4 s | |

## Decisions

- **Progreso estimado, no medido.** El backend devuelve el WAV entero. Enviar el avance real exigiría cambiar la respuesta de los cuatro motores, y aun así no diría cuánto falta.
- **Coste fijo más coste por carácter.** En las voces clonadas, el fijo depende de la duración de su referencia.
- **Aprende de cada generación.** Guarda en el navegador, por voz, cuánto se desvió la estimación, y la promedia con lo anterior. Así se ajusta a otros equipos. Se promedia desde la primera: en las pruebas, una generación tardó cuatro veces lo previsto, quizá por esperar a otra (el backend hace una cada vez).
- **La barra no llega al final antes de tiempo.** Al acercarse a lo previsto avanza cada vez más despacio, sin pasar del 95 %, y si se retrasa, el texto lo dice.
- **El tiempo que falta no se anuncia a los lectores de pantalla** en cada cambio: solo el inicio y el final. La barra se puede consultar.
