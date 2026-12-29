# Instalación desde cero

Todo es gratis. Haz los pasos en orden.

## 1. Crea tu bot de Telegram

1. En Telegram, abre **@BotFather** (el que tiene la marca azul).
2. Escribe `/newbot`, ponle un nombre y un usuario que acabe en `bot`.
3. Te dará un **token**. Guárdalo y no lo enseñes a nadie: quien lo tenga controla tu bot.

## 2. Prepara tu hoja (mejor desde un ordenador)

1. Crea una hoja de cálculo nueva en Google Sheets.
2. Entra en **Extensiones → Apps Script**.
3. Borra lo que haya y pega todo el contenido de [`hoja/Codigo.gs`](../hoja/Codigo.gs).
4. Si quieres que te salude por tu nombre, escríbelo en `const NOMBRE = "";`. Guarda.
5. Arriba, elige la función **`preparar`** y pulsa **Ejecutar**.
6. Google pedirá permiso. Como el script es tuyo y no está verificado, saldrá un aviso: **Configuración avanzada → Ir a (tu proyecto)**.
7. En el **Registro de ejecución** aparece tu **clave**. Cópiala.
8. **Implementar → Nueva implementación → Aplicación web**. Ejecutar como: **Yo**. Quién tiene acceso: **Cualquier usuario**.
9. Copia la **dirección** que acaba en `/exec`.

La dirección es pública, pero sin la clave no hace nada. No publiques ninguna de las dos.

Ahora pon tu horario en la pestaña `Horario` y tu deporte en `Deporte`: vienen con ejemplos.

## 3. Prepara el móvil

1. Instala **[F-Droid](https://f-droid.org)**, y desde F-Droid instala **Termux** y **Termux:Boot**. No uses las versiones de Google Play.
2. Abre Termux:Boot una vez.
3. En los ajustes de Android, a Termux y a Termux:Boot quítales el ahorro de batería. En algunas marcas hay que permitir también el **inicio automático**.

## 4. Instala

Conéctate al wifi, abre Termux y escribe:

```
pkg update && pkg install git
git clone https://github.com/mfbarcam-afk/jarvis-termux
cd jarvis-termux
bash instalar.sh
```

El instalador te pedirá el token, que escribas un código a tu bot, la dirección `/exec`, la clave y el modelo. Al final descarga el modelo (entre 1 y 3 GB).

## 5. Comprueba

Escribe `/ayuda` a tu bot.

## Seguridad

- No compartas la hoja con nadie: quien pueda editarla puede ver la clave.
- No publiques capturas donde salgan el token, la clave, la dirección `/exec` o tus gastos.
- **Si se filtra el token:** escribe `/revoke` a @BotFather.
- **Si se filtra la clave:** en Apps Script, **Configuración del proyecto → Propiedades de la secuencia de comandos**, borra `CLAVE` y vuelve a ejecutar `preparar`.
- En los dos casos, ejecuta después `python configurar.py` y `bash arrancar.sh`.

## Si algo falla

| Qué pasa | Qué mirar |
|---|---|
| El bot no contesta | `tail -20 datos/bot.log` y después `bash arrancar.sh` |
| "La hoja no ha podido hacerlo" | Que la implementación permita "Cualquier usuario" |
| Cambiaste el código de la hoja y no se nota | **Implementar → Gestionar implementaciones → lápiz → Nueva versión** |
| La IA no contesta | `tail -20 datos/ollama.log`; prueba un modelo más pequeño |
| Deja de funcionar al rato | Android está cerrando Termux: revisa la batería (paso 3) |

Antes de copiar un registro para pedir ayuda, comprueba que no contiene claves ni direcciones.
