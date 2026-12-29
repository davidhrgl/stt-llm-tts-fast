# Design

## Mediciones

Qwen3-TTS solo acepta una referencia, así que los audios se unen en uno, separados por 0,3 s, con sus transcripciones seguidas. Voz sintética, M1 Pro, sin sesión ni LLM en marcha, mediana de cuatro frases:

| Referencia | Primer audio | Síntesis / duración | Parecido de timbre |
|---|---|---|---|
| 18 s | 470 ms | 0,59 | 0,986 |
| 25 s | 539 ms | 0,60 | 0,987 |
| 37 s | 636 ms | 0,66 | 0,988 |
| 45 s | 707–738 ms | 0,68–0,69 | 0,986 |
| 49 s | 762–771 ms | 0,67 | 0,986 |
| 54 s | 1332–2220 ms | 0,99–1,59 | 0,987 |

## Decisions

- **50 segundos en total.** A los 54 s la síntesis deja de ir más rápido que la voz, y en la conversación se cortaría.
- **Cada audio se valida por separado**, con las reglas de siempre (5 a 30 s, volumen y saturación), y el error dice cuál falla.
- **Los audios se unen al crear la voz.** El resto del sistema sigue viendo una referencia y una transcripción.
- **Tras crear la voz, la lista se conserva**, para probar otra combinación sin volver a grabar.

## Risks

- Más audio no mejoró el parecido con la voz sintética, que es muy uniforme. Con una voz real puede ser distinto: se comprueba comparando voces hechas con uno y con varios audios.
- Con más audio, cada frase tarda algo más en empezar a sonar en la conversación.
- «Generar audio» prepara la referencia en cada petición: una frase corta tardó 17,5 s con dos audios (39 s) y 4,8 s con uno (21 s). La primera, con el modelo aún sin leer del disco, 31 s. Guardar la referencia ya preparada lo evitaría; queda para otro cambio.
