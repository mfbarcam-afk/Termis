# Prueba: ¿entiende el modelo del móvil lo que quieres decir?
# No apunta nada en la hoja. Solo pregunta al modelo y cuenta aciertos.
# Las frases llevan jerga de estudiante en España: cámbialas por las tuyas
import json, sys, time, urllib.request
from config import DATOS as CARPETA, MODELO

URL = "http://localhost:11434/api/chat"

INSTRUCCIONES = """Clasificas mensajes de un estudiante de España para su asistente. Responde solo con JSON.

intencion:
- recordatorio: quiere que le recuerdes o apuntes algo que tiene que hacer
- gasto: ha pagado o gastado dinero
- ingreso: ha recibido dinero
- dinero: pregunta cómo va de dinero
- agenda: pregunta qué tiene que hacer hoy
- charla: cualquier otra cosa

importe: euros del gasto o ingreso; si no hay, 0.
categoria (solo gastos): comida, transporte, ocio, estudios, ropa, salud, hogar u otros; si no es gasto, "".
periodo (solo dinero): "semana" si habla de la semana; si no, "mes".

Ejemplos:
"que no se me olvide regar las plantas" -> recordatorio
"han volado 8 euros en el bus" -> gasto, 8, transporte
"mi tía me ha soltado 50" -> ingreso, 50
"voy bien de pasta?" -> dinero, mes
"qué planes tengo" -> agenda
"he sacado un 8 en mates" -> charla"""

FORMATO = {"type": "object", "properties": {
    "intencion": {"type": "string", "enum": ["recordatorio", "gasto", "ingreso", "dinero", "agenda", "charla"]},
    "importe": {"type": "number"},
    "categoria": {"type": "string", "enum": ["", "comida", "transporte", "ocio", "estudios", "ropa", "salud", "hogar", "otros"]},
    "periodo": {"type": "string", "enum": ["", "semana", "mes"]}},
    "required": ["intencion", "importe", "categoria", "periodo"]}

# (frase, intención correcta, datos que también deben acertar)
PRUEBAS = [
    ("recuérdame mañana a las 9 llamar a mamá", "recordatorio", {}),
    ("recuerda que el viernes tengo que entregar el trabajo", "recordatorio", {}),
    ("acuérdate de que mañana tengo dentista a las 5", "recordatorio", {}),
    ("apúntate que el lunes hay examen de micro", "recordatorio", {}),
    ("apúntalo: comprar pan esta tarde", "recordatorio", {}),
    ("el jueves me tengo que acordar de pagar el gimnasio", "recordatorio", {}),
    ("me han crujido 40 euros en el taller de la bici", "gasto", {"importe": 40, "categoria": ["transporte"]}),
    ("me he fundido 25 pavos de fiesta", "gasto", {"importe": 25, "categoria": ["ocio"]}),
    ("me he comprado una camiseta por 15 euros", "gasto", {"importe": 15, "categoria": ["ropa"]}),
    ("me he gastado 12,50 en una pizza", "gasto", {"importe": 12.5, "categoria": ["comida"]}),
    ("he pagado 30 del gimnasio", "gasto", {"importe": 30, "categoria": ["salud", "ocio"]}),
    ("me he dejado doce pavos en un libro de la carrera", "gasto", {"importe": 12, "categoria": ["estudios"]}),
    ("he cobrado 300 de la beca", "ingreso", {"importe": 300}),
    ("me han dado 20 euros mis abuelos", "ingreso", {"importe": 20}),
    ("me han ingresado 150", "ingreso", {"importe": 150}),
    ("he ganado 10 euros en una apuesta con un colega", "ingreso", {"importe": 10}),
    ("me han pagado 45 por las clases particulares", "ingreso", {"importe": 45}),
    ("como voy este mes de dinero", "dinero", {"periodo": "mes"}),
    ("como voy esta semana de dinero", "dinero", {"periodo": "semana"}),
    ("que tan tieso estoy", "dinero", {}),
    ("que me toca hoy", "agenda", {}),
    ("que tengo que hacer hoy", "agenda", {}),
    ("algo para hoy?", "agenda", {}),
    ("qué es la inflación", "charla", {}),
    ("cuéntame un chiste", "charla", {}),
    ("he ganado el partido de pádel", "charla", {}),
    ("estoy muerto de sueño", "charla", {}),
]


def preguntar(frase):
    datos = {"model": MODELO, "stream": False, "think": False, "format": FORMATO,
             "options": {"temperature": 0, "num_ctx": 2048},
             "messages": [{"role": "system", "content": INSTRUCCIONES},
                          {"role": "user", "content": frase}]}
    peticion = urllib.request.Request(URL, json.dumps(datos).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(peticion, timeout=600) as r:
        return json.loads(json.load(r)["message"]["content"])


def correcto(salida, intencion, datos):
    if salida.get("intencion") != intencion:
        return False
    for clave, esperado in datos.items():
        valor = salida.get(clave)
        if clave == "categoria":
            if valor not in esperado:
                return False
        elif valor != esperado:
            return False
    return True


def main():
    global MODELO
    if len(sys.argv) > 1:  # para probar otro: python bot/probar_ia.py lfm3
        MODELO = sys.argv[1]
    print(f"Modelo: {MODELO}. {len(PRUEBAS)} frases, tarda unos minutos.")
    aciertos, intenciones, tiempos, lineas = 0, 0, [], []
    for numero, (frase, intencion, datos) in enumerate(PRUEBAS, 1):
        inicio = time.time()
        try:
            salida = preguntar(frase)
        except Exception as error:
            salida = {"error": str(error)}
        tiempos.append(time.time() - inicio)
        bien = correcto(salida, intencion, datos)
        aciertos += bien
        intenciones += salida.get("intencion") == intencion
        linea = f"{numero:2} {'OK ' if bien else 'MAL'} {tiempos[-1]:4.0f}s  {frase}"
        if not bien:
            linea += f"\n      dijo: {json.dumps(salida, ensure_ascii=False)}"
        print(linea, flush=True)
        lineas.append(linea)
    total = len(PRUEBAS)
    medio = sorted(tiempos)[total // 2]
    resumen = (f"RESULTADO: {aciertos}/{total} completas, {intenciones}/{total} intención correcta, "
               f"tiempo típico {medio:.0f} s")
    print(resumen)
    (CARPETA / "resultados_ia.txt").write_text("\n".join(lineas + [resumen]), encoding="utf-8")


if __name__ == "__main__":
    main()
