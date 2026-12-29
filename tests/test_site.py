"""Pruebas de empaquetado con un sitio ficticio en un directorio temporal."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from actualizar_arc import ajustar_dias
from assemble_site import ARC as BASE, TIRO, assemble

ARC = BASE | {"tiro.json", "tiro/demo.jpg"}

HTML = '<script src="./datos.js"></script>\n'


class SiteTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in BASE:
            self.write(name, "demo")
        self.write("index.html", HTML)
        self.datos()
        self.tiro()

    def write(self, name, text, folder="sitio"):
        path = self.root / folder / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(text, encoding="utf-8")

    def datos(self, **extra):
        datos = {"sesiones": [{"fecha": "2026-12-17", **extra}], "carreras": [], "peso": [], "vo2max": []}
        self.write("datos.js", "Object.assign(globalThis.ARC_DATA, " + json.dumps(datos) + ");\n")

    def tiro(self, foto="demo.jpg", **extra):
        datos = {k: {} for k in TIRO} | {"photos": {"Demo": "demo.jpg"}, "days": [{"date": "2026-12-17", **extra}]}
        self.write("tiro.json", json.dumps(datos))
        self.write(foto, "demo", "sitio/tiro")

    def dia(self, **dia):
        self.write("dias.json", json.dumps({"creado": "2026-12-17", "dias": [{"fecha": "2026-12-17", **dia}]}))

    def published(self):
        site = self.root / "_site"
        return {p.relative_to(site).as_posix() for p in site.rglob("*") if p.is_file()}

    def test_publica_solo_lo_previsto_y_versiona_los_datos(self):
        self.write("notas.txt", "no publicar")
        self.write("plan.json", "{}")
        self.write("otra.jpg", "no publicar", "sitio/tiro")
        self.assertEqual(assemble(self.root), len(ARC))
        self.assertEqual(self.published(), ARC)
        self.assertRegex((self.root / "_site/index.html").read_text(encoding="utf-8"), r'"\./datos\.js\?v=[0-9a-f]{12}"')

    def test_bloquea_campos_no_previstos(self):
        for field in ("notas", "pulso", "ppm"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.datos(**{field: "demo"})
                assemble(self.root)

    def test_bloquea_datos_de_tiro_privados_o_sin_foto(self):
        for extra in ({"rpe": 8}, {"best": [{"source_url": "x"}]}, {"nota": "/Users/demo/foto.png"}, {"nota": "/workspace/x"}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.tiro(**extra)
                assemble(self.root)
        self.tiro()
        (self.root / "sitio/tiro/demo.jpg").unlink()
        self.write("Demo.JPG", "demo", "sitio/tiro")
        with self.assertRaises(ValueError):
            assemble(self.root)

    def test_bloquea_el_motivo_de_un_descanso(self):
        self.dia(titulo="Descanso", descanso="Sin entreno")
        assemble(self.root)
        self.assertIn("dias.json", self.published())
        for dia in ({"titulo": "Viaje", "descanso": "Sin entreno"}, {"titulo": "Descanso", "descanso": "Cita"},
                    {"titulo": "Descanso", "nota": "demo"}):
            with self.subTest(dia=dia), self.assertRaises(ValueError):
                self.dia(**dia)
                assemble(self.root)

    def test_ajusta_solo_los_pesos_sin_fijar(self):
        def serie(lb, **extra):
            return {"series": 3, "reps": 5, "lb": lb, **extra}
        def sesion(fecha, *series):
            return {"fecha": fecha, "ejercicios": [{"nombre": "Press banca", "series": list(series)}]}
        sesiones = [sesion("2026-09-01", serie(300)), sesion("2026-12-10", serie(165)),
                    sesion("2026-12-15", serie(200, calentamiento=True), serie(155), serie(None)), sesion("2026-12-20", serie(175))]
        self.dia(titulo="Torso", ejercicios=[{"nombre": "Press banca", "lb": None, "auto": True},
                                             {"nombre": "Press banca", "lb": 135}, {"nombre": "Remo", "lb": 45, "auto": True}])
        archivo = self.root / "sitio/dias.json"
        self.assertTrue(ajustar_dias(archivo, sesiones))
        lbs = [e["lb"] for e in json.loads(archivo.read_text(encoding="utf-8"))["dias"][0]["ejercicios"]]
        self.assertEqual(lbs, [155, 135, None])
        self.assertFalse(ajustar_dias(archivo, sesiones))
        assemble(self.root)

    def test_fotos_de_lastre_y_recortes_registrados(self):
        self.write("index.html", HTML + "const beltPhotoWeights = new Set([5]);\nsrc='./recorte-'")
        self.write("lastre-005.webp", "demo")
        with self.assertRaises(ValueError):
            assemble(self.root)
        self.write("recorte-005.webp", "demo")
        self.write("lastre-010.webp", "no publicar")
        assemble(self.root)
        self.assertEqual(self.published(), ARC | {"lastre-005.webp", "recorte-005.webp"})

    def test_bloquea_restos_y_falta_de_version(self):
        self.write("antiguo.json", "{}", "_site")
        with self.assertRaises(ValueError):
            assemble(self.root)
        (self.root / "_site/antiguo.json").unlink()
        self.write("index.html", "sin datos")
        with self.assertRaises(ValueError):
            assemble(self.root)


if __name__ == "__main__":
    unittest.main()
