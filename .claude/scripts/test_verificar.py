"""Pruebas de verificar.py. Cada una monta un repositorio temporal de verdad.

    python -m unittest discover -s .claude/scripts
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

GUION = Path(__file__).with_name("verificar.py")
PY = f'"{sys.executable}"'


class Caso(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        (self.dir / ".claude/scripts").mkdir(parents=True)
        shutil.copy(GUION, self.dir / ".claude/scripts/verificar.py")
        self.pon(".gitignore", ".claude/.verificar/\nveces.txt\n")
        # Cada ejecución deja una línea: así se cuenta cuántas veces corrió.
        self.pon("paso.py", "import sys, pathlib\n"
                 "with open('veces.txt', 'a') as f: f.write(' '.join(sys.argv[1:]) + '\\n')\n"
                 "sys.exit('MAL' in pathlib.Path('src/a.py').read_text())\n")
        self.pon("src/a.py", "x = 1\n")
        self.git("init", "-q")
        self.commit()

    def pon(self, ruta, texto):
        p = self.dir / ruta
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texto, encoding="utf-8")

    def git(self, *args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
                       cwd=self.dir, check=True, capture_output=True)

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "x")

    def config(self, texto):
        self.pon("verificar.toml", texto.replace("PASO", f"'{PY} paso.py"))

    def corre(self, *args, entrada=""):
        r = subprocess.run([sys.executable, ".claude/scripts/verificar.py", *args], cwd=self.dir,
                           input=entrada.encode(), capture_output=True)
        self.assertEqual(r.stderr.decode(), "")
        return r.returncode, r.stdout.decode("utf-8")

    def veces(self):
        p = self.dir / "veces.txt"
        return p.read_text().splitlines() if p.exists() else []


class Pasos(Caso):
    BASE = "[[paso]]\nnombre = 't'\ncomando = PASO'\n"

    def test_verde_y_rojo(self):
        self.config(self.BASE)
        self.assertEqual(self.corre()[0], 0)
        self.pon("src/a.py", "MAL = 1\n")
        codigo, salida = self.corre()
        self.assertEqual(codigo, 1)
        self.assertIn("ROJO", salida)

    def test_no_repite_lo_que_no_ha_cambiado(self):
        self.config(self.BASE)
        self.corre()
        self.assertIn("IGUAL", self.corre()[1])
        self.pon("README.md", "un documento no invalida el código\n")
        self.corre()
        self.assertEqual(len(self.veces()), 1)
        self.pon("src/a.py", "x = 2\n")
        self.corre()
        self.assertEqual(len(self.veces()), 2)
        self.corre("--sin-cache")
        self.assertEqual(len(self.veces()), 3)

    def test_un_rojo_no_se_guarda_y_volver_atras_se_comprueba(self):
        self.config(self.BASE)
        self.corre()
        self.pon("src/a.py", "MAL = 1\n")
        self.assertEqual(self.corre()[0], 1)
        self.assertEqual(self.corre()[0], 1)
        self.pon("src/a.py", "x = 1\n")
        self.assertEqual(self.corre()[0], 0)
        self.assertEqual(len(self.veces()), 4)

    def test_borrar_o_anadir_un_fichero_invalida(self):
        self.config(self.BASE)
        self.pon("src/b.py", "y = 1\n")
        self.corre()
        (self.dir / "src/b.py").unlink()
        self.corre()
        self.pon("src/nuevo.py", "")
        self.corre()
        self.assertEqual(len(self.veces()), 3)

    def test_cambiar_el_comando_invalida(self):
        self.config(self.BASE)
        self.corre()
        self.config("[[paso]]\nnombre = 't'\ncomando = PASO otro'\n")
        self.corre()
        self.assertEqual(len(self.veces()), 2)

    def test_lo_que_no_comprueba_nada_no_es_verde(self):
        self.config("")
        self.assertEqual(self.corre()[0], 2)
        self.config(self.BASE + "mira = ['no/existe/**']\n")
        self.assertEqual(self.corre()[0], 2)
        self.config("[[paso]\n")
        self.assertEqual(self.corre()[0], 2)

    def test_cierre_solo_al_cerrar(self):
        self.config(self.BASE + "cuando = 'cierre'\n")
        self.corre()
        self.assertEqual(self.veces(), [])
        self.corre("--cierre")
        self.assertEqual(len(self.veces()), 1)

    def test_corta_lo_que_se_cuelga(self):
        self.pon("lento.py", "import time; print('empiezo', flush=True); time.sleep(60)\n")
        self.config(f"[[paso]]\nnombre = 't'\ncomando = '{PY} lento.py'\nlimite = 2\n")
        codigo, salida = self.corre()
        self.assertEqual(codigo, 1)
        self.assertIn("cortado", salida)


class Specs(Caso):
    def setUp(self):
        super().setUp()
        self.config(Pasos.BASE)

    def cierra(self, spec, test=""):
        self.pon("specs/rachas.md", spec)
        self.pon("tests/test_r.py", test)
        return self.corre("--cierre")

    def test_requisito_sin_test(self):
        codigo, salida = self.cierra("- **RACHA-1** — a\n")
        self.assertEqual(codigo, 1)
        self.assertIn("RACHA-1", salida)

    def test_las_dos_formas_de_citar(self):
        spec = "- **RACHA-1** — a\n- **RACHA-12** — b\n"
        self.assertEqual(self.cierra(spec, "def test_racha_1_x(): ...\n# RACHA-12\n")[0], 0)
        # RACHA-12 no cuenta como cita de RACHA-1.
        self.assertEqual(self.cierra(spec, "# RACHA-12\n")[0], 1)

    def test_cita_de_un_requisito_que_ya_no_existe(self):
        codigo, salida = self.cierra("- **RACHA-1** — a\n", "# RACHA-1 RACHA-9 UTF-8\n")
        self.assertEqual(codigo, 1)
        self.assertIn("RACHA-9", salida)
        self.assertNotIn("UTF-8", salida)

    def test_los_tests_de_la_plantilla_no_cuentan(self):
        self.pon(".claude/scripts/test_x.py", "# RACHA-1 RACHA-9\n")
        salida = self.cierra("- **RACHA-1** — a\n")[1]
        self.assertIn("RACHA-1", salida)
        self.assertNotIn("RACHA-9", salida)

    def test_manual_vale_salvo_en_silencioso(self):
        self.assertEqual(self.cierra("- **RACHA-1** [manual: widget] — a\n")[0], 0)
        self.assertEqual(self.cierra("- **RACHA-1** [silencioso] [manual: x] — a\n")[0], 1)

    def test_numero_repetido(self):
        self.pon("specs/otra.md", "- **RACHA-1** — b\n")
        self.assertIn("dos veces", self.cierra("- **RACHA-1** — a\n", "# RACHA-1\n")[1])

    def test_no_se_mira_fuera_del_cierre(self):
        self.pon("specs/rachas.md", "- **RACHA-1** — a\n")
        self.assertEqual(self.corre()[0], 0)


class Mutantes(Caso):
    CFG = ("[criticas]\nrutas = ['src/pagos/**']\n" + Pasos.BASE
           + "[[paso]]\nnombre = 'm'\ncuando = 'mutantes'\ncomando = PASO mut {ficheros}'\n")

    def mut(self):
        return [v for v in self.veces() if v.startswith("mut")]

    def test_solo_los_criticos_que_cambian_y_una_vez(self):
        self.pon("src/pagos/a.py", "a = 1\n")
        self.pon("src/pagos/b.py", "b = 1\n")
        self.config(self.CFG)
        self.commit()
        self.pon("src/a.py", "x = 2\n")
        self.assertIn("no toca rutas críticas", self.corre("--cierre")[1])
        self.assertEqual(self.mut(), [])
        self.pon("src/pagos/a.py", "a = 2\n")
        self.assertIn("crítico: toca src/pagos/a.py", self.corre("--cierre")[1])
        self.pon("tests/test_x.py", "# un test nuevo no relanza los mutantes\n")
        self.corre("--cierre")
        self.assertEqual(self.mut(), ["mut src/pagos/a.py"])

    def test_no_bloquean(self):
        self.config(self.CFG.replace("PASO mut {ficheros}'", f"'{PY} -c \"exit(1)\"'"))
        self.commit()
        self.pon("src/pagos/a.py", "a = 1\n")
        for _ in range(2):
            codigo, salida = self.corre("--cierre")
            self.assertEqual(codigo, 0)
            self.assertIn("MIRA", salida)

    def test_si_se_cortan_a_medias_el_codigo_vuelve_a_su_sitio(self):
        self.pon("rompe.py", "import sys, time\n"
                 "open(sys.argv[1], 'w').write('a = ROTO')\ntime.sleep(60)\n")
        self.config(self.CFG.replace("PASO mut {ficheros}'", f"'{PY} rompe.py {{ficheros}}'\nlimite = 2"))
        self.commit()
        self.pon("src/pagos/a.py", "a = 1\n")
        antes = (self.dir / "src/pagos/a.py").read_bytes()
        salida = self.corre("--cierre")[1]
        self.assertIn("se han restaurado", salida)
        self.assertEqual((self.dir / "src/pagos/a.py").read_bytes(), antes)

    def test_esperan_a_que_lo_demas_este_en_verde(self):
        self.config(self.CFG)
        self.commit()
        self.pon("src/pagos/a.py", "a = 1\n")
        self.pon("src/a.py", "MAL = 1\n")
        self.assertIn("ESPERA", self.corre("--cierre")[1])
        self.assertEqual(self.mut(), [])


class Hook(Caso):
    def hook(self, **entrada):
        codigo, salida = self.corre("--hook", entrada=json.dumps(entrada))
        self.assertEqual(codigo, 0)
        return json.loads(salida) if salida.strip() else None

    def test_calla_si_no_hay_nada_que_mirar(self):
        self.config("")
        self.pon("src/a.py", "MAL = 1\n")
        self.assertIsNone(self.hook())
        self.config(Pasos.BASE)
        self.pon("src/a.py", "x = 1\n")
        self.commit()
        self.pon("PLAN.md", "solo documentos\n")
        self.assertIsNone(self.hook())
        self.assertEqual(self.veces(), [])

    def test_en_rojo_devuelve_el_error_una_vez(self):
        self.config(Pasos.BASE)
        self.pon("src/a.py", "MAL = 1\n")
        self.assertEqual(self.hook(stop_hook_active=False)["decision"], "block")
        segunda = self.hook(stop_hook_active=True)
        self.assertNotIn("decision", segunda)
        self.assertIn("ROJO", segunda["systemMessage"])

    def test_config_rota_avisa_sin_atrapar(self):
        self.config("[[paso]\n")
        self.assertIn("systemMessage", self.hook())


if __name__ == "__main__":
    unittest.main()
