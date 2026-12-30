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

    def test_un_md_que_no_es_documentacion_invalida(self):
        self.config(self.BASE)
        self.pon("contenido/hola.md", "a\n")
        self.corre()
        self.pon("contenido/hola.md", "b\n")
        self.corre()
        self.assertEqual(len(self.veces()), 2)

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


    def test_los_solo_no_coinciden_con_nadie(self):
        # Cada paso apunta cuándo empieza y cuándo acaba.
        self.pon("lento.py", "import sys, time\n"
                 "a = time.time(); time.sleep(.6)\n"
                 "open(sys.argv[1] + '.t', 'w').write(f'{a} {time.time()}')\n")
        self.pon(".gitignore", ".claude/.verificar/\n*.t\n")
        self.config("".join(f"[[paso]]\nnombre = '{n}'\ncomando = '{PY} lento.py {n}'\nsolo = {s}\n"
                            for n, s in (("a", "false"), ("b", "false"), ("c", "true"), ("d", "true"))))
        self.assertEqual(self.corre()[0], 0)
        t = {n: [float(x) for x in (self.dir / f"{n}.t").read_text().split()] for n in "abcd"}
        self.assertLess(max(t["a"][0], t["b"][0]), min(t["a"][1], t["b"][1]))  # a la vez
        self.assertLessEqual(max(t["a"][1], t["b"][1]), t["c"][0])
        self.assertLessEqual(t["c"][1], t["d"][0])

    def test_un_campo_mal_escrito_se_dice(self):
        self.config(self.BASE + "sólo = true\n".replace("ó", "o") + "limit = 3\n")
        codigo, salida = self.corre()
        self.assertEqual(codigo, 2)
        self.assertIn("limit", salida)

    def test_una_errata_no_apaga_la_vigilancia(self):
        # Lección: `[critica]` o `rutas` sin corchetes daban "no toca rutas críticas".
        for texto in ("[critica]\nrutas = ['src/**']\n", "[criticas]\nruta = ['src/**']\n",
                      "[criticas]\nrutas = 'src/**'\n", "[specs]\ntest = ['t/**']\n"):
            with self.subTest(texto):
                self.config(self.BASE + texto)
                self.assertEqual(self.corre("--cierre")[0], 2)
        for texto in ("[[pasos]]\nnombre = 't'\ncomando = PASO'\n", self.BASE + "mira = 'src/**'\n",
                      self.BASE + "limite = '3'\n", self.BASE + "solo = 'si'\n"):
            with self.subTest(texto):
                self.config(texto)
                self.assertEqual(self.corre()[0], 2)

    def test_dice_en_la_rapida_si_toca_algo_critico(self):
        self.config(self.BASE + "[criticas]\nrutas = ['src/pagos/**']\n")
        self.commit()
        self.assertNotIn("NIVEL", self.corre()[1])
        self.pon("src/pagos/cobro.py", "x = 2\n")
        self.assertIn("crítico: toca src/pagos/cobro.py", self.corre()[1])


class Base(Caso):
    """Contra qué se compara. Lo crítico no deja de serlo por hacer un commit."""

    def setUp(self):
        super().setUp()
        self.git("branch", "-M", "main")
        self.config(Pasos.BASE + "[criticas]\nrutas = ['src/pagos/**']\n")
        self.pon("src/pagos/cobro.py", "x = 1\n")
        self.commit()

    def toca_y_commitea(self):
        self.pon("src/pagos/cobro.py", "x = 2\n")
        self.commit()

    def nivel(self, *args):
        codigo, salida = self.corre("--cierre", *args)
        self.assertEqual(codigo, 0, salida)
        return next(l for l in salida.splitlines() if l.startswith("NIVEL"))

    def test_en_una_rama_cuentan_sus_commits(self):
        self.git("checkout", "-qb", "cambio")
        self.toca_y_commitea()
        self.assertIn("crítico: toca src/pagos/cobro.py", self.nivel())

    def test_en_la_principal_solo_lo_sin_commitear(self):
        self.toca_y_commitea()
        self.assertIn("no toca", self.nivel())
        self.assertIn("git diff HEAD", self.nivel())

    def test_lo_que_avanza_la_principal_no_es_del_cambio(self):
        self.git("checkout", "-qb", "cambio")
        self.git("checkout", "-q", "main")
        self.toca_y_commitea()
        self.git("checkout", "-q", "cambio")
        self.pon("src/a.py", "x = 3\n")
        self.commit()
        self.assertIn("no toca", self.nivel())

    def test_avisa_si_cambia_lo_que_se_comprueba(self):
        # Lección: Claude edita por la terminal, y un hook de Edit y Write no lo ve.
        self.pon("pyproject.toml", "[project]\nversion = '1'\n")
        self.commit()
        self.assertNotIn("MIRA", self.corre("--cierre")[1])
        self.pon("pyproject.toml", "[project]\nversion = '2'\n")
        self.assertNotIn("MIRA", self.corre("--cierre")[1])
        self.pon("pyproject.toml", "[project]\nversion = '2'\n[tool.ruff]\nignore = ['E']\n")
        self.pon("web/tsconfig.json", "{}\n")
        self.config(Pasos.BASE)
        codigo, salida = self.corre("--cierre")
        self.assertEqual(codigo, 0)
        linea = next(l for l in salida.splitlines() if l.startswith("MIRA"))
        for f in ("pyproject.toml", "web/tsconfig.json", "verificar.toml"):
            self.assertIn(f, linea)

    def test_avisa_si_relaja_la_configuracion_de_otra_forma(self):
        antes = "[tool.ruff.lint]\nignore = [\n  'E501',\n]\n[tool.coverage.report]\nfail_under = 80\n"
        self.pon("pyproject.toml", antes)
        self.pon("package.json", '{"scripts": {"test": "vitest"}, "dependencies": {"a": "1"}}')
        self.commit()
        for ruta, texto, avisa in (
                ("pyproject.toml", antes.replace("  'E501',\n", "  'E501',\n  'F401',\n"), True),
                ("pyproject.toml", antes.replace("80", "5"), True),
                ("pyproject.toml", antes + "[tool.uv.sources]\na = { path = 'x' }\n", False),
                ("package.json", '{"scripts": {"test": "exit 0"}, "dependencies": {"a": "1"}}', True),
                ("package.json", '{"scripts": {"test": "vitest"}, "dependencies": {"a": "2"}}', False),
                ("vite.config.ts", "export default {}", True)):
            with self.subTest(texto):
                self.pon(ruta, texto)
                self.assertEqual("lo que se comprueba" in self.corre("--cierre")[1], avisa)
                self.git("add", "-A")
                self.git("stash", "-q")

    def test_avisa_si_una_ruta_critica_no_encuentra_nada(self):
        self.config(Pasos.BASE + "[criticas]\nrutas = ['src/pagos/**', 'src/cobros/**']\n")
        self.commit()
        linea = next(l for l in self.corre("--cierre")[1].splitlines() if "crítica" in l)
        self.assertIn("src/cobros/**", linea)
        self.assertNotIn("src/pagos/**", linea)

    def test_rama_principal_con_otro_nombre(self):
        self.git("branch", "-M", "trunk")
        self.assertNotIn("--base", self.nivel())  # es la única rama: es la principal
        self.git("checkout", "-qb", "cambio")
        self.toca_y_commitea()
        self.assertIn("--base", self.nivel())
        self.git("config", "init.defaultBranch", "trunk")
        self.assertIn("crítico", self.nivel())

    def test_lo_ya_revisado_no_se_revisa_otra_vez(self):
        self.git("checkout", "-qb", "cambio")
        self.pon("src/pagos/cobro.py", "x = 2\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "Cobrar\n\nRevision: 0")
        self.assertIn("crítico", self.nivel())
        self.pon("src/pagos/cobro.py", "x = 3\n")
        self.git("add", "-A")
        self.git("commit", "-qm", "Cobrar\n\nRequisitos: PAGO-1\nRevision: 1")
        self.pon("src/a.py", "x = 4\n")
        self.assertIn("no toca", self.nivel())

    def test_el_primer_push_no_tiene_base(self):
        # GitHub manda ceros como commit anterior.
        self.assertIn("crítico", self.nivel("--base", "0" * 40))

    def test_base_a_mano(self):
        self.toca_y_commitea()
        self.assertIn("crítico", self.nivel("--base", "HEAD~1"))
        codigo, salida = self.corre("--cierre", "--base", "no-existe")
        self.assertEqual(codigo, 2)
        self.assertIn("no-existe", salida)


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

    def test_un_requisito_mal_escrito_no_pasa_en_silencio(self):
        for mal in ("- **SESIÓN-1** — a\n", "- **PAGO-WEB-1** — a\n", "1. **RACHA-1** — a\n"):
            with self.subTest(mal):
                codigo, salida = self.cierra(mal)
                self.assertEqual(codigo, 1)
                self.assertIn("no se reconoce", salida)

    def test_avisa_de_los_tests_saltados_sin_bloquear(self):
        codigo, salida = self.cierra(
            "- **RACHA-1** — a\n", "@unittest.skip('ya')\ndef test_racha_1(): ...\n")
        self.assertEqual(codigo, 0)
        self.assertRegex(salida, r"MIRA .*saltados.*:1")
        salida = self.cierra("- **RACHA-1** — a\n", "def test_racha_1(): skip = it = 1\n")[1]
        self.assertNotIn("saltados", salida)

    def test_formatos_corrientes_que_no_son_la_forma(self):
        for mal in ("- **RACHA-1:** a", "- [ ] **RACHA-1** — a", "- **RACHA-1 [silencioso]** — a",
                    "**RACHA-1** — a", "- RACHA-1 — a", "| **RACHA-1** | a |", "Cuenta los días."):
            with self.subTest(mal):
                self.assertEqual(self.cierra(mal + "\n", "")[0], 1)
        bien = "- **RACHA-1** — a\n\nNo cubre RACHA-2.\n\n<!-- - **RACHA-9** — un ejemplo -->\n"
        self.assertEqual(self.cierra(bien, "# RACHA-1\n")[0], 0)

    def test_una_variable_no_es_una_cita(self):
        spec = "- **USUARIO-1** — a\n"
        self.assertEqual(self.cierra(spec, "usuario_1 = crear()\nid = 'usuario-1'\n")[0], 1)
        self.assertEqual(self.cierra(spec, "def test_usuario_1_x(): usuario_3 = 'usuario-3'\n")[0], 0)
        dos = spec + "- **USUARIO-2** — b\n"
        self.assertEqual(self.cierra(dos, "def test_usuario_1_usuario_2(): ...\n")[0], 0)

    def test_mas_formas_de_saltarse_un_test(self):
        spec = "- **RACHA-1** — a\n"
        for linea, avisa in (("pytestmark = pytest.mark.skip('x')", True), ("raise unittest.SkipTest('x')", True),
                             ("modelo.fit(X, y)", False), ("fit('x', () => {})", True),
                             ("@pytest.mark.skipif(WINDOWS, reason='x')", False)):
            with self.subTest(linea):
                self.assertEqual("saltados" in self.cierra(spec, f"# RACHA-1\n{linea}\n")[1], avisa)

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

    def test_borrar_o_mover_un_critico_es_critico(self):
        self.pon("src/pagos/a.py", "a = 1\n")
        self.pon("src/pagos/b.py", "b = 1\n")
        self.config(self.CFG)
        self.commit()
        (self.dir / "src/pagos/a.py").unlink()
        self.git("mv", "src/pagos/b.py", "src/b.py")
        self.assertIn("crítico: toca src/pagos/a.py, src/pagos/b.py", self.corre("--cierre")[1])
        self.assertEqual(self.mut(), [])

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

    def test_avisa_una_vez_de_que_toca_algo_critico(self):
        self.config(Pasos.BASE + "[criticas]\nrutas = ['src/pagos/**']\n")
        self.commit()
        self.pon("src/pagos/cobro.py", "x = 1\n")
        self.assertIn("src/pagos/cobro.py", self.hook()["systemMessage"])
        self.pon("src/pagos/cobro.py", "x = 2\n")
        self.assertIsNone(self.hook())
        self.pon("src/pagos/otro.py", "x = 2\n")
        self.assertIn("src/pagos/otro.py", self.hook()["systemMessage"])
        self.commit()
        self.pon("src/pagos/cobro.py", "x = 3\n")
        self.assertIsNotNone(self.hook())  # otro cambio, otro aviso

    def test_avisa_una_vez_de_que_cambia_lo_que_se_comprueba(self):
        self.config(Pasos.BASE)
        self.commit()
        self.pon(".claude/settings.json", "{}")  # no es código, y aun así se dice
        self.assertIn(".claude/settings.json", self.hook()["systemMessage"])
        self.assertIsNone(self.hook())
        self.pon("web/tsconfig.json", "{}")
        self.assertIn("web/tsconfig.json", self.hook()["systemMessage"])
        self.assertIsNone(self.hook(hook_event_name="SubagentStop"))

    def test_mira_el_worktree_en_el_que_se_trabaja(self):
        # Lección: el hook corre desde la carpeta principal, y daba por bueno el worktree.
        self.config(Pasos.BASE)
        self.commit()
        copia = self.dir / ".claude/worktrees/uno"
        self.git("worktree", "add", "-q", "-b", "uno", str(copia))
        self.assertIsNone(self.hook(cwd=str(copia)))
        (copia / "src/a.py").write_text("MAL = 1\n", encoding="utf-8")
        self.assertIsNone(self.hook(cwd=str(self.dir)))
        self.assertEqual(self.hook(cwd=str(copia))["decision"], "block")
        self.assertEqual(self.hook(cwd=str(copia / "src"))["decision"], "block")

    def test_no_ejecuta_el_verificador_de_otro_repositorio(self):
        self.config(Pasos.BASE)
        self.commit()
        otro = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, otro, ignore_errors=True)
        (otro / ".claude/scripts").mkdir(parents=True)
        (otro / ".claude/scripts/verificar.py").write_text("print('AJENO')", encoding="utf-8")
        subprocess.run(["git", "init", "-q"], cwd=otro, check=True, capture_output=True)
        self.assertIsNone(self.hook(cwd=str(otro)))

    def test_config_rota_avisa_sin_atrapar(self):
        self.config("[[paso]\n")
        self.assertIn("systemMessage", self.hook())


if __name__ == "__main__":
    unittest.main()
