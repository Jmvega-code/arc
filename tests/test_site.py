"""Pruebas de empaquetado con un sitio ficticio en un directorio temporal."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from assemble_site import ARC, assemble

HTML = '<script src="./datos.js"></script>\n'


class SiteTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ARC:
            self.write(name, "demo")
        self.write("index.html", HTML)
        self.datos()

    def write(self, name, text, folder="sitio"):
        path = self.root / folder / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(text, encoding="utf-8")

    def datos(self, **extra):
        datos = {"sesiones": [{"fecha": "2026-12-17", **extra}], "carreras": [], "peso": [], "vo2max": []}
        self.write("datos.js", "Object.assign(globalThis.ARC_DATA, " + json.dumps(datos) + ");\n")

    def dia(self, **dia):
        self.write("dias.json", json.dumps({"creado": "2026-12-17", "dias": [{"fecha": "2026-12-17", **dia}]}))

    def published(self):
        return {p.name for p in (self.root / "_site").iterdir()}

    def test_publica_solo_lo_previsto_y_versiona_los_datos(self):
        self.write("notas.txt", "no publicar")
        self.write("plan.json", "{}")
        self.assertEqual(assemble(self.root), len(ARC))
        self.assertEqual(self.published(), ARC)
        self.assertRegex((self.root / "_site/index.html").read_text(encoding="utf-8"), r'"\./datos\.js\?v=[0-9a-f]{12}"')

    def test_bloquea_campos_no_previstos(self):
        for field in ("notas", "pulso", "ppm"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.datos(**{field: "demo"})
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
