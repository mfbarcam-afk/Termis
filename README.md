# Termis: un asistente personal en un móvil viejo

> Versión en español. La versión en inglés está en la [rama `main`](https://github.com/mfbarcam-afk/Termis).

Un bot de Telegram que corre **en tu propio móvil Android**, con un modelo de IA local, y guarda tus datos en **tu propia hoja de Google**. Sin servidores de pago.

## Qué hace

| | Ejemplo de lo que le escribes |
|---|---|
| Gastos e ingresos, con presupuestos | `me he gastado 12 en una pizza` |
| Recordatorios, con avisos 60 y 15 minutos antes y a la hora | `recuérdame mañana a las 9 llamar a casa` |
| Parte de la mañana: horario, deporte y recordatorios | llega solo |
| Plan de estudio que reparte los temas en tus huecos libres | `plan de estudio` |
| Predicción de fin de mes | `¿llego a fin de mes?` |
| Entrenador que sube la dificultad poco a poco | `cómo voy con el deporte` |
| Detective de hábitos: gasto, estudio y deporte | `mis hábitos` |
| Charla con la IA | `qué es la inflación` |

## Cómo funciona

```mermaid
flowchart LR
    T[Tu Telegram] <--> B[Bot en tu móvil<br>Termux + Python]
    B <--> O[IA local<br>Ollama]
    B <--> H[Tu hoja de Google<br>Apps Script]
```

La idea principal: **las cuentas y las fechas las hace el código, no la IA.** El modelo solo entiende frases y conversa, y el bot pide confirmación antes de apuntar nada.

## Instalación

Necesitas un Android de 64 bits (mejor con 6 GB de RAM o más), Telegram y una cuenta de Google.

**Sigue la [guía paso a paso](docs/instalacion.md).** Después mira [cómo se usa](docs/uso.md) y [cómo adaptarlo](docs/personalizar.md).

## Qué modelo de IA usar

Puedes usar **cualquier modelo de [Ollama](https://ollama.com/library)** que quepa en tu móvil. Como orientación, estos son los que probé con 27 frases en español:

| Modelo | Descarga | Frases bien entendidas | Tiempo por frase |
|---|---|---|---|
| `lfm3` | 1,1 GB | 18 de 27 | 8 s |
| `qwen3.5:2b` | 2,7 GB | 23 de 27 | 11 s |
| `qwen3.5:2b-q4_K_M` (recomendado) | 1,9 GB | 23 de 27 | 9 s |

Medido en un Xiaomi 11 Lite 5G con 7 GB de RAM. En otro móvil cambiará. Para medir el tuyo:

```
python bot/probar_ia.py nombre-del-modelo
```

## Privacidad y límites

- La IA se ejecuta en el móvil. Tus mensajes sí pasan por **Telegram**, y tus datos se guardan en **Google Sheets**: no es todo local. Guardar los datos solo en el teléfono sería posible cambiando el código, pero hoy no está hecho.
- El bot solo contesta a tu usuario de Telegram.
- Tus claves se guardan en `datos/config.json`, que no se sube a GitHub.
- Está pensado para un estudiante en España: frases, euros y hora de Madrid. Se puede personalizar según el ámbito.
- La IA se equivoca. La predicción y el plan de estudio son orientativos.

## Proyecto de iniciación

- Es un proyecto de aprendizaje con el que aprender a usar tanto la IA, comparar modelos, usar la terminal con comodidad, servidores y recolectar datos propios de una manera sencilla y de manera semi-local. 

## Créditos

Proyecto de [mfbarcam-afk](https://github.com/mfbarcam-afk), desarrollado con ayuda de Claude (Anthropic). Licencia [MIT](LICENSE).
