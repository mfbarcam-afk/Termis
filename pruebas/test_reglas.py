# Pruebas de las reglas, sin internet ni claves. Uso: python -m unittest discover pruebas
import json, os, sys, tempfile, unittest
from datetime import date, datetime
from pathlib import Path

carpeta = Path(tempfile.mkdtemp())
(carpeta / "config.json").write_text(json.dumps(
    {"token": "x", "mi_id": 1, "url": "http://localhost:1", "clave": "x", "modelo": "x"}))
os.environ["JARVIS_DATOS"] = str(carpeta)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bot"))

import asistente, entreno, estudio, frases, prediccion


class Frases(unittest.TestCase):
    ahora = datetime(2026, 1, 5, 10, 0)  # un lunes

    def test_numeros_escritos(self):
        self.assertEqual(frases.cifras("a las seis"), "a las 6")
        self.assertEqual(frases.cifras("veinte euros"), "20 euros")
        self.assertEqual(frases.cifras("12 en una pizza"), "12 en una pizza")
        self.assertEqual(frases.cifras("en una hora"), "en 1 hora")

    def test_fecha_y_hora(self):
        fecha, hora, texto, _ = frases.entender("mañana a las 9 llamar a casa", self.ahora)
        self.assertEqual((fecha, hora, texto), (date(2026, 1, 6), "09:00", "llamar a casa"))

    def test_miles_con_punto(self):
        self.assertEqual(asistente.buscar_importe("he cobrado 1.200 euros")[0], 1200)
        self.assertEqual(asistente.buscar_importe("he pagado 1.250,50")[0], 1250.5)
        self.assertEqual(asistente.buscar_importe("he pagado 12.50")[0], 12.5)

    def test_importe_y_categoria(self):
        self.assertEqual(asistente.buscar_importe("me he gastado 12,50 en una pizza")[0], 12.5)
        self.assertEqual(asistente.buscar_categoria("me he gastado 12 en una pizza"), "comida")


class Estudio(unittest.TestCase):
    def test_avisa_si_no_cabe(self):
        datos = {"huecos": {"lunes": [["08:00", "09:00"]]}, "hechas": [],
                 "examenes": [{"asignatura": "A", "fecha": "2026-01-13", "temas": "5", "dificultad": 1}]}
        plan, avisos = estudio.calcular(datos, date(2026, 1, 5))
        self.assertEqual(len(plan), 2)
        self.assertIn("no te cabe", avisos[0])


    def test_parcial_y_final_no_comparten_temas(self):
        datos = {"huecos": {"lunes": [["08:00", "12:00"]]},
                 "hechas": [{"fecha": "2026-01-05", "asignatura": "A", "tarea": "Tema 1", "hecho": True}],
                 "examenes": [{"asignatura": "A", "fecha": "2026-01-10", "temas": "1", "dificultad": 1},
                              {"asignatura": "A", "fecha": "2026-06-10", "temas": "1", "dificultad": 1}]}
        plan, _ = estudio.calcular(datos, date(2026, 1, 12))
        self.assertIn("Tema 1", [s["tarea"] for s in plan])


class Prediccion(unittest.TestCase):
    def test_los_fijos_no_cuentan_en_la_media(self):
        datos = {"hoy": "2026-01-10", "primera": "2026-01-01", "limites": {},
                 "fijos": [{"tipo": "Gasto", "importe": 200}],
                 "movimientos": [
                     {"fecha": "2026-01-01", "tipo": "Ingreso", "importe": 500, "categoria": ""},
                     {"fecha": "2026-01-02", "tipo": "Gasto", "importe": 200, "categoria": "hogar"},
                     {"fecha": "2026-01-03", "tipo": "Gasto", "importe": 50, "categoria": "ocio"}]}
        resultado = prediccion.calcular(datos)
        self.assertEqual(resultado["media"], 5)
        self.assertEqual(resultado["saldo"], 500 - 250 - 5 * 21)


class Entreno(unittest.TestCase):
    def nivel(self, *resultados):
        historial = [{"fecha": f"2026-01-{i:02d}", "rutina": "Fuerza", "resultado": r}
                     for i, r in enumerate(resultados, 1)]
        return entreno.estado(historial, "Fuerza")[0]

    def test_sube_con_dos_faciles_seguidas(self):
        self.assertEqual(self.nivel("fácil", "fácil"), 1)
        self.assertEqual(self.nivel("fácil", "dolor", "fácil"), 0)


if __name__ == "__main__":
    unittest.main()
