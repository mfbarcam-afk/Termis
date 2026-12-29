# Por dentro

| Archivo | Qué hace |
|---|---|
| `bot/bot.py` | Recibe los mensajes de Telegram |
| `bot/asistente.py` | Entiende la frase: primero reglas, y si no bastan, la IA |
| `bot/frases.py` | Fechas, horas y números escritos |
| `bot/gastos.py` | Habla con la hoja |
| `bot/avisador.py` | Todo lo que llega sin que lo pidas |
| `bot/estudio.py`, `prediccion.py`, `entreno.py`, `habitos.py` | Una función cada uno |
| `bot/probar_ia.py` | Mide cuánto entiende un modelo |
| `hoja/Codigo.gs` | Lee y escribe en la hoja |

## Decisiones de diseño

- **Reglas antes que IA.** Lo habitual se resuelve al instante y sin errores de invención.
- **La IA no calcula.** Importes, fechas y sumas salen del código.
- **Confirmación antes de guardar.** Un malentendido no llega a la hoja.
- **Sin librerías externas.** Solo Python estándar.

## Pruebas

```
python -m unittest discover pruebas
```
