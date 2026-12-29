# Cómo adaptarlo

Después de cambiar cualquier archivo, reinicia:

```
bash arrancar.sh
```

| Quieres cambiar | Dónde |
|---|---|
| Modelo de IA | `datos/config.json`, línea `modelo` (antes: `ollama pull nombre`) |
| Modelo siempre cargado | `arrancar.sh`, línea `OLLAMA_KEEP_ALIVE` (después: `pkill -f "ollama serve"` y arranca) |
| Hora del parte y antelación de los avisos | `bot/avisador.py` |
| Duración de las sesiones y hora de la pregunta | `bot/estudio.py` |
| Cuántos días usa la predicción | `bot/prediccion.py` |
| Cómo sube la dificultad del deporte | `bot/entreno.py` |
| Cuándo una diferencia de hábitos es clara | `bot/habitos.py` |
| Palabras de cada categoría y formas de hablar | `bot/asistente.py` |
| Tu nombre y la zona horaria | `hoja/Codigo.gs` (y publica una versión nueva) |
