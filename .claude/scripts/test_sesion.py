"""Pruebas de sesion.py: lo que se le cuenta a Claude al abrir la sesión."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "hooks/sesion.py"


class Sesion(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        (self.dir / ".claude/hooks").mkdir(parents=True)
        shutil.copy(HOOK, self.dir / ".claude/hooks/sesion.py")
        subprocess.run(["git", "init", "-q"], cwd=self.dir, check=True, capture_output=True)

    def dice(self, plan=None):
        if plan is not None:
            (self.dir / "PLAN.md").write_text(plan, encoding="utf-8")
        r = subprocess.run([sys.executable, ".claude/hooks/sesion.py"], cwd=self.dir, capture_output=True)
        self.assertEqual((r.returncode, r.stderr), (0, b""))
        return r.stdout.decode("utf-8")

    def test_calla_si_no_hay_nada_en_curso(self):
        self.assertEqual(self.dice(), "")
        self.assertEqual(self.dice("## Ahora\n\n<!-- aquí va\nel cambio -->\n\n## Siguiente\n\n- algo\n"), "")
        self.assertEqual(self.dice("## Ahora\n\nNada en curso.\n"), "")

    def test_la_plantilla_recien_copiada_calla(self):
        self.assertEqual(self.dice((HOOK.parents[2] / "PLAN.md").read_text(encoding="utf-8")), "")

    def test_cuenta_lo_que_esta_a_medias(self):
        salida = self.dice("## Ahora\n\n**Racha** · tarea 2, ñandú\n\n## Siguiente\n\n- otra cosa\n")
        self.assertIn("tarea 2, ñandú", salida)
        self.assertIn("PLAN.md", salida.split("Sin commitear")[1])
        self.assertNotIn("otra cosa", salida)

    def test_no_se_come_el_contexto(self):
        self.assertLess(len(self.dice("## Ahora\n\n" + "x" * 50_000)), 5000)


if __name__ == "__main__":
    unittest.main()
