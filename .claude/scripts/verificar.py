#!/usr/bin/env python3
"""El único comando de verificación. Lee los pasos de verificar.toml.

    bash .claude/verificar.sh             pasos rápidos
    bash .claude/verificar.sh --cierre    todo, más specs y mutantes
    ... --sin-cache                       repite aunque nada haya cambiado
    ... --base REF                        contra qué se compara (en un CI)

Por qué existe, en vez de lanzar los comandos sueltos:
- Un paso en verde no se repite hasta que cambia algo de lo que mira. Así la
  sesión, el hook y el revisor pueden pedir la misma comprobación sin pagarla
  tres veces.
- En verde ocupa una línea por paso; en rojo, el final del error. La salida
  entera queda en .claude/.verificar/<paso>.log y no llena el contexto.
- Los mutantes corren una vez por versión del código crítico, y solo sobre los
  ficheros que cambian.

Sin dependencias: Python 3.11+ y git.
"""
import argparse
import concurrent.futures
import functools
import hashlib
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import time
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CONFIG = RAIZ / "verificar.toml"
ESTADO = RAIZ / ".claude" / ".verificar"
CUANDO = ("siempre", "cierre", "mutantes")
# Lo que puede llevar verificar.toml. Una errata aquí apagaría la vigilancia sin avisar.
TABLAS = {"paso": {"nombre": str, "comando": str, "cuando": str, "mira": list,
                   "limite": (int, float), "solo": bool},
          "criticas": {"rutas": list}, "specs": {"tests": list}}
SIN_NADA = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"  # el árbol vacío de git
LINEAS_DE_ERROR = 40
# Lo que no es código no invalida un paso que no dice qué mira.
# Solo los documentos de la plantilla: otro .md puede ser un dato que la aplicación lee.
NO_ES_CODIGO = ("**/README.md", "**/CLAUDE.md", "CLAUDE.local.md", "PLAN.md",
                "specs/**/*.md", "docs/**/*.md", ".claude/**")
TESTS = ("tests/**", "test/**", "**/tests/**", "**/__tests__/**", "**/test_*",
         "**/*_test.*", "**/*.test.*", "**/*.spec.*", "**/src/test/**")


class ConfigError(Exception):
    pass


# --- ficheros ---------------------------------------------------------------

def _git(*args: str, en: Path | None = None) -> list[str]:
    r = subprocess.run(["git", *args], cwd=en or RAIZ, capture_output=True)
    if r.returncode:
        raise ConfigError("git " + " ".join(args) + ": " + r.stderr.decode("utf-8", "replace").strip())
    return [p for p in r.stdout.decode("utf-8", "replace").split("\0") if p]


def _git_linea(*args: str, en: Path | None = None) -> str:
    """La salida de una orden que devuelve una línea; vacía si falla."""
    try:
        return "".join(_git(*args, en=en)).strip()
    except ConfigError:
        return ""


def base_del_cambio(pedida: str | None = None) -> tuple[str, str]:
    """(Contra qué se compara, un aviso o ""). En la rama principal, HEAD. En otra, su
    último commit ya revisado o, si no lo hay, donde se separó: si no, un commit a medias
    escondería lo crítico que ya se ha tocado."""
    if pedida and not pedida.strip("0"):
        return SIN_NADA, ""  # lo que manda GitHub en el primer push de una rama
    if pedida:
        base = _git_linea("merge-base", pedida, "HEAD")
        if not base:
            raise ConfigError(f"--base {pedida}: no existe o no comparte historia (¿clon parcial?)")
        return base, ""
    remota = _git_linea("symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    principales = [r for r in ("main", "master", _git_linea("config", "init.defaultBranch"), remota) if r]
    if _git_linea("rev-parse", "--abbrev-ref", "HEAD") in {r.removeprefix("origin/") for r in principales}:
        return "HEAD", ""
    bases = {b for r in principales if (b := _git_linea("merge-base", r, "HEAD"))}
    if not bases:
        unica = len(_git_linea("for-each-ref", "--format=%(refname)", "refs/heads").splitlines()) < 2
        return "HEAD", "" if unica else (" · no sé cuál es la rama principal, así que los commits "
                                         "de esta no cuentan: usa --base <rama>")
    # La más cercana: una rama principal sin actualizar arrastraría cambios de otros.
    base = min(bases, key=lambda b: int(_git_linea("rev-list", "--count", f"{b}..HEAD") or 0))
    revisado = _git_linea("log", "-1", "--first-parent", "--format=%H", "--extended-regexp",
                          "--grep", "^Revision: [12]", f"{base}..HEAD")
    return revisado or base, ""


def todos() -> list[str]:
    return sorted({p for p in _git("ls-files", "-co", "--exclude-standard", "-z")
                   if (RAIZ / p).is_file()})


def tocados(base: str = "HEAD") -> list[str]:
    """Lo distinto de la base: cambiado, nuevo o borrado. Sin commits, todo.

    Con --no-renames, mover un fichero cuenta también como borrarlo de su sitio.
    """
    try:
        distintos = _git("diff", "--name-only", "--no-renames", "--relative", "-z", base)
    except ConfigError:
        return todos()
    return sorted({*distintos, *_git("ls-files", "-o", "--exclude-standard", "-z")})


def hay_cambios_de_codigo() -> bool:
    return any(not casa(p, NO_ES_CODIGO) for p in tocados())


@functools.lru_cache(maxsize=None)
def _regex(glob: str) -> re.Pattern[str]:
    partes = re.split(r"(\*\*/|\*\*|\*|\?)", glob)
    trad = {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}
    return re.compile("".join(trad.get(p, re.escape(p)) for p in partes) + r"\Z")


def casa(ruta: str, globs) -> bool:
    return any(_regex(g).match(ruta) for g in globs)


@functools.lru_cache(maxsize=None)
def _contenido(ruta: str) -> str:
    return hashlib.sha256((RAIZ / ruta).read_bytes()).hexdigest()


def huella(paso: dict, ficheros: list[str]) -> str:
    h = hashlib.sha256(paso["comando"].encode())
    for f in ficheros:
        h.update(f"\0{f}\0{_contenido(f)}".encode())
    return h.hexdigest()


# --- configuración ----------------------------------------------------------

def _comprueba_la_forma(cfg: dict) -> None:
    for tabla, valor in cfg.items():
        if tabla not in TABLAS:
            raise ConfigError(f"no existe la tabla {tabla}; las que hay: {', '.join(TABLAS)}")
        if (tabla == "paso") != isinstance(valor, list):
            raise ConfigError("se escribe [[paso]], [criticas] y [specs]")
        for campos in valor if tabla == "paso" else [valor]:
            donde = f"paso {campos.get('nombre', '')}" if tabla == "paso" else tabla
            for campo, v in campos.items():
                tipo = TABLAS[tabla].get(campo)
                if tipo is None:
                    raise ConfigError(f"{donde}: no existe el campo {campo}")
                if not isinstance(v, tipo) or (campo == "limite" and isinstance(v, bool)):
                    raise ConfigError(f"{donde}: {campo} no puede ser {v!r}")
                if tipo is list and not all(isinstance(x, str) for x in v):
                    raise ConfigError(f"{donde}: {campo} es una lista de textos")


def lee_config() -> dict:
    try:
        cfg = tomllib.loads(CONFIG.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ConfigError("falta verificar.toml") from None
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"verificar.toml no se puede leer: {e}") from None
    _comprueba_la_forma(cfg)
    criticas = cfg.get("criticas", {}).get("rutas", [])
    nombres = set()
    for p in cfg.setdefault("paso", []):
        nombre = p.get("nombre", "")
        if not re.fullmatch(r"[\w-]+", nombre) or nombre in nombres:
            raise ConfigError(f"nombre de paso vacío, repetido o con espacios: {nombre!r}")
        nombres.add(nombre)
        if not p.get("comando"):
            raise ConfigError(f"el paso {nombre} no tiene comando")
        if p.setdefault("cuando", "siempre") not in CUANDO:
            raise ConfigError(f"el paso {nombre}: cuando debe ser uno de {', '.join(CUANDO)}")
        if p["cuando"] == "mutantes":
            p.setdefault("mira", criticas)
            if not p["mira"]:
                raise ConfigError(f"el paso {nombre} necesita [criticas] rutas")
        # Un glob que no encuentra nada daría un verde que no comprueba nada.
        if p.get("mira") and p["cuando"] != "mutantes":
            sin_nada = [g for g in p["mira"] if not any(casa(f, [g]) for f in todos())]
            if len(sin_nada) == len(p["mira"]):
                raise ConfigError(f"el paso {nombre}: 'mira' no encuentra ningún fichero")
    return cfg


def mirados(paso: dict, ficheros: list[str]) -> list[str]:
    if paso.get("mira"):
        # verificar.toml no se añade: la huella ya incluye el comando.
        return [f for f in ficheros if casa(f, paso["mira"])]
    return [f for f in ficheros if not casa(f, NO_ES_CODIGO) and f != CONFIG.name]


# --- ejecución --------------------------------------------------------------

def _mata(p: subprocess.Popen) -> None:
    """El árbol entero, por PID: con shell=True, matar solo la shell deja vivos
    a los hijos."""
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    else:
        os.killpg(p.pid, signal.SIGKILL)
    p.wait()


def ejecuta(paso: dict, ficheros: list[str]) -> dict:
    comando = paso["comando"]
    if "{ficheros}" in comando:
        junta = subprocess.list2cmdline if os.name == "nt" else shlex.join
        comando = comando.replace("{ficheros}", junta(ficheros))
    log = ESTADO / f"{paso['nombre']}.log"
    limite = paso.get("limite", 300)
    inicio = time.monotonic()
    # A fichero y no a una tubería: un nieto que la deje abierta colgaría la espera.
    with log.open("wb") as salida:
        p = subprocess.Popen(comando, shell=True, cwd=RAIZ, stdin=subprocess.DEVNULL,
                             stdout=salida, stderr=subprocess.STDOUT,
                             env={**os.environ, "PYTHONUTF8": "1", **paso.get("_entorno", {})},
                             start_new_session=os.name != "nt")
        try:
            codigo = p.wait(timeout=limite)
        except subprocess.TimeoutExpired:
            _mata(p)
            codigo = None
    lineas = log.read_text(encoding="utf-8", errors="replace").strip().splitlines()
    if codigo is None:
        lineas.append(f"[cortado: pasó de {limite} s]")
    return {"ok": codigo == 0, "segundos": time.monotonic() - inicio,
            "final": "\n".join(lineas[-LINEAS_DE_ERROR:])}


def _lee_estado() -> dict:
    try:
        return json.loads((ESTADO / "estado.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _guarda_estado(estado: dict) -> None:
    tmp = ESTADO / f"estado.{os.getpid()}.tmp"
    tmp.write_text(json.dumps(estado, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(ESTADO / "estado.json")


def _sangra(texto: str) -> str:
    return "\n".join("    " + linea for linea in texto.splitlines())


# --- specs ------------------------------------------------------------------

_REQUISITO = re.compile(r"^\s*[-*]\s+\*\*([A-Z][A-Z0-9]*)-(\d+)\*\*(.*)$", re.M)
# Algo con pinta de requisito: en negrita donde sea, o al empezar una lista.
_PARECE_REQUISITO = re.compile(
    r"^[ \t]*(?:[-*+|]|\d+[.)]|#+)?[ \t]*(?:\[.\][ \t]*)?\*\*[^\W\d][^*\s]*-\d+\b[^*\n]*\*\*.*$"
    r"|^[ \t]*[-*+][ \t]+[A-Z][A-Z0-9]*-\d+[ \t]*[—–:-].*$", re.M)


# Un test saltado cita su requisito y no lo comprueba. Un `.only` salta todos los demás.
_SALTADO = re.compile(
    r"\b(?:unittest|pytest\.mark)\.(?:skip|xfail)\b|\bpytest\.skip\(|\bself\.skipTest\(|\bSkipTest\b"
    r"|\b(?:it|test|describe|suite|context)\.(?:skip|only|todo|fixme)\b"
    r"|(?<![.\w])(?:xit|xtest|xdescribe|fit|fdescribe)\(|\bt\.Skip(?:f|Now)?\(|#\[ignore|@Disabled\b|@Ignore\b")


def _tests(cfg: dict) -> list[str]:
    # .claude/ trae sus propios tests, con requisitos de ejemplo.
    globs = cfg.get("specs", {}).get("tests", TESTS)
    return [f for f in todos() if casa(f, globs) and not casa(f, NO_ES_CODIGO)]


def tests_saltados(cfg: dict) -> list[str]:
    return [f"{f}:{n}" for f in _tests(cfg)
            for n, linea in enumerate((RAIZ / f).read_text(encoding="utf-8", errors="replace")
                                      .splitlines(), 1) if _SALTADO.search(linea)]


# Lo que decide qué se comprueba. Un agente atascado tiende a relajar la regla (un `ignore`,
# un `strict: false`) en vez de arreglar el código, y el diff lo esconde entre lo demás.
_DEL_HARNESS = (".claude/hooks/**", ".claude/rules/**", ".claude/scripts/**", ".claude/agents/**",
                ".claude/settings.json", ".claude/verificar.sh", "verificar.toml", ".githooks/**",
                ".github/workflows/**")
_DE_HERRAMIENTAS = re.compile(
    r"\.?eslintrc(\.\w+)?|eslint\.config\.\w+|\.?prettierrc(\.\w+)?|prettier\.config\.\w+"
    r"|tsconfig(\.[\w-]+)?\.json|biome\.jsonc?|\.?ruff\.toml|\.?mypy\.ini|\.flake8|\.pylintrc"
    r"|pytest\.ini|setup\.cfg|tox\.ini|noxfile\.py|\.coveragerc|\.golangci\.\w+|\.stylelintrc(\.\w+)?"
    r"|\.gitleaks\.toml|(vitest|jest|vite|playwright|cypress)\.config\.\w+", re.I)
_EMPAQUETA = {"uv", "poetry", "pdm", "hatch", "setuptools", "setuptools_scm"}


def _que_comprueba(ruta: str, texto: str) -> object:
    """De un manifiesto, la parte que decide qué se comprueba. Las dependencias no."""
    try:
        if ruta.endswith("package.json"):
            datos = json.loads(texto or "{}")
            return [datos.get(k) for k in ("scripts", "jest", "vitest", "eslintConfig")]
        return {k: v for k, v in tomllib.loads(texto).get("tool", {}).items() if k not in _EMPAQUETA}
    except (ValueError, AttributeError):
        return texto


def config_tocada(rutas: list[str], base: str = "HEAD") -> list[str]:
    """Lo cambiado que decide qué se comprueba. Se mira el resultado y no la edición: Claude
    escribe a menudo por la terminal, y un hook de Edit no lo ve."""
    def decide(f: str) -> bool:
        nombre = Path(f).name
        if nombre not in ("pyproject.toml", "package.json"):
            return casa(f, _DEL_HARNESS) or bool(_DE_HERRAMIENTAS.fullmatch(nombre))
        ahora = (RAIZ / f).read_text(encoding="utf-8", errors="replace") if (RAIZ / f).is_file() else ""
        return _que_comprueba(f, _git_linea("show", f"{base}:./{f}")) != _que_comprueba(f, ahora)

    return [f for f in rutas if decide(f)]


def revisa_specs(cfg: dict) -> tuple[int, list[str]]:
    """Cada requisito de specs/ lo cita algún test, y ningún test cita uno que
    no existe. Así una spec que se queda vieja se pone en rojo. Devuelve cuántos hay
    y los fallos.

    Comprueba que el test existe, no que sea bueno: eso lo mira el revisor.
    """
    ficheros = todos()
    requisitos: dict[tuple[str, int], tuple[str, str]] = {}
    fallos = []
    for f in ficheros:
        if not casa(f, ["specs/**/*.md"]) or Path(f).name.startswith("_"):
            continue
        texto = re.sub(r"<!--.*?-->", "", (RAIZ / f).read_text(encoding="utf-8"), flags=re.S)
        # Uno mal escrito no se vigilaría, y nadie se enteraría.
        mal = [m.group(0).strip()[:60] for m in _PARECE_REQUISITO.finditer(texto)
               if not _REQUISITO.match(m.group(0))]
        fallos += [f"{f}: '{linea}' no se reconoce como requisito. La forma es '- **RACHA-1** — …': "
                   "guion, mayúsculas sin acentos y un solo guion en el nombre" for linea in mal]
        if not mal and not _REQUISITO.search(texto):
            fallos.append(f"{f} no tiene ningún requisito. Si no es una spec, que su nombre empiece por _")
        for prefijo, num, resto in _REQUISITO.findall(texto):
            clave = (prefijo, int(num))
            if clave in requisitos:
                fallos.append(f"{prefijo}-{num} está dos veces: {requisitos[clave][0]} y {f}")
            requisitos[clave] = (f, resto)
    if not requisitos:
        return 0, fallos
    prefijos = "|".join(sorted({p for p, _ in requisitos}, key=len, reverse=True))
    # Vale RACHA-3 en un texto, y racha_3 solo en el nombre de un test: una variable
    # `usuario_1` no es una cita de USUARIO-1.
    en_texto = re.compile(rf"(?<![A-Za-z0-9])({prefijos})-(\d+)(?!\d)")
    en_nombre = re.compile(rf"(?<![A-Za-z0-9])({prefijos})_(\d+)(?!\d)", re.I)
    citados: dict[tuple[str, int], str] = {}
    for f in _tests(cfg):
        texto = (RAIZ / f).read_text(encoding="utf-8", errors="replace")
        nombres = " ".join(re.findall(r"\btest\w+", texto, re.I))
        for prefijo, num in en_texto.findall(texto) + en_nombre.findall(nombres):
            citados.setdefault((prefijo.upper(), int(num)), f)
    for (prefijo, num), (f, resto) in sorted(requisitos.items()):
        manual, silencioso = "[manual:" in resto, "[silencioso]" in resto
        if manual and silencioso:
            fallos.append(f"{prefijo}-{num} ({f}) falla en silencio: no puede ser [manual]")
        elif not manual and (prefijo, num) not in citados:
            fallos.append(f"{prefijo}-{num} ({f}) no tiene ningún test que lo cite")
    for (prefijo, num), f in sorted(citados.items()):
        if (prefijo, num) not in requisitos:
            fallos.append(f"{f} cita {prefijo}-{num}, que no está en specs/")
    return len(requisitos), fallos


# --- orquestación -----------------------------------------------------------

def criticas_tocadas(cfg: dict, cambio: list[str]) -> list[str]:
    return [f for f in cambio if casa(f, cfg.get("criticas", {}).get("rutas", []))]


def verifica(cfg: dict, cierre: bool, sin_cache: bool, base: str = "HEAD",
             aviso: str = "") -> tuple[bool, str]:
    """(todo en verde, informe)."""
    ESTADO.mkdir(parents=True, exist_ok=True)
    estado, informe, verde = _lee_estado(), [], True
    ficheros = todos()
    pendientes = []
    for p in cfg["paso"]:
        if p["cuando"] == "siempre" or (cierre and p["cuando"] == "cierre"):
            h = huella(p, mirados(p, ficheros))
            if not sin_cache and estado.get(p["nombre"], {}).get("huella") == h:
                informe.append(f"IGUAL  {p['nombre']} (en verde y sin cambios desde entonces)")
            else:
                pendientes.append((p, h))
    # A la vez, menos los `solo`: comparten puerto, base de datos o carpeta de salida.
    juntos = [x for x in pendientes if not x[0].get("solo")]
    for tanda in [juntos, *([x] for x in pendientes if x[0].get("solo"))]:
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as hilos:
            resultados = [(p, h, hilos.submit(ejecuta, p, [])) for p, h in tanda]
        for p, h, tarea in resultados:
            r = tarea.result()
            if r["ok"]:
                estado[p["nombre"]] = {"huella": h}
                informe.append(f"OK     {p['nombre']} ({r['segundos']:.1f} s)")
            else:
                verde = False
                estado.pop(p["nombre"], None)
                informe.append(f"FALLA  {p['nombre']} ({r['segundos']:.1f} s) · entero en "
                               f".claude/.verificar/{p['nombre']}.log\n{_sangra(r['final'])}")
    if not cierre and (tocadas := criticas_tocadas(cfg, tocados())):
        informe.append("NIVEL  crítico: toca " + ", ".join(tocadas))
    if cierre:
        cuantos, fallos = revisa_specs(cfg)
        verde = verde and not fallos
        informe.append("FALLA  specs\n" + _sangra("\n".join(fallos)) if fallos
                       else f"OK     specs ({cuantos} requisitos)")
        if saltados := tests_saltados(cfg):
            informe.append(f"MIRA   {len(saltados)} tests saltados, que no comprueban nada: "
                           + ", ".join(saltados[:10]) + (" …" if len(saltados) > 10 else ""))
        cambio = tocados(base)
        if config := config_tocada(cambio, base):
            informe.append("MIRA   cambia lo que se comprueba, y eso lo aprueba el humano: "
                           + ", ".join(config[:10]) + (" …" if len(config) > 10 else ""))
        if vacias := [g for g in cfg.get("criticas", {}).get("rutas", [])
                      if not any(casa(f, [g]) for f in ficheros)]:
            informe.append("MIRA   ninguna ruta casa con esta ruta crítica, ¿se ha movido?: " + ", ".join(vacias))
        tocadas = criticas_tocadas(cfg, cambio)
        informe.append(("NIVEL  crítico: toca " + ", ".join(tocadas) if tocadas
                        else "NIVEL  no toca rutas críticas") + f" · el cambio es: git diff {base[:12]}{aviso}")
        # Al final y en serie: hay herramientas que mutan el fichero en su sitio,
        # y con los tests en paralelo darían resultados falsos.
        for p in (p for p in cfg["paso"] if p["cuando"] == "mutantes"):
            objetivo = [f for f in cambio if casa(f, p["mira"]) and (RAIZ / f).is_file()]
            informe.append(_mutantes(p, objetivo, estado, verde, sin_cache))
    _guarda_estado(estado)
    return verde, "\n".join(informe)


def _mutantes(p: dict, objetivo: list[str], estado: dict, verde: bool, sin_cache: bool) -> str:
    """Informa, no bloquea: un superviviente es una pregunta, no un fallo."""
    if not objetivo:
        return f"NADA   {p['nombre']} (no cambia ningún fichero crítico)"
    if not verde:
        return f"ESPERA {p['nombre']} (se lanza cuando lo demás esté en verde)"
    h = huella(p, objetivo)
    previo = estado.get(p["nombre"], {})
    if sin_cache or previo.get("huella") != h:
        r, tocados = _muta_y_restaura(p, objetivo)
        previo = estado[p["nombre"]] = {"huella": h, "ok": r["ok"], "final": r["final"]}
        origen = f"{r['segundos']:.1f} s"
        if tocados:
            origen += "; dejó cambiados " + ", ".join(tocados) + ", y se han restaurado"
    else:
        origen = "resultado guardado: el código crítico no ha cambiado"
    if previo["ok"]:
        return f"OK     {p['nombre']} ({origen})"
    return (f"MIRA   {p['nombre']} ({origen}) · no bloquea: decide por cada superviviente "
            f"si falta un test · últimas {LINEAS_DE_ERROR} líneas; entero en "
            f".claude/.verificar/{p['nombre']}.log\n{_sangra(previo['final'])}")


def _muta_y_restaura(p: dict, objetivo: list[str]) -> tuple[dict, list[str]]:
    """Estas herramientas rompen el código a propósito. Si una se corta a medias, el
    fallo se quedaría puesto: se guarda el original y se devuelve siempre.

    Sin bytecode, porque Python reutiliza el .pyc si coinciden fecha y tamaño: el del
    último mutante seguía ejecutándose con el fuente ya restaurado.
    """
    original = {f: (RAIZ / f).read_bytes() for f in objetivo}
    tocados = []
    try:
        r = ejecuta({**p, "_entorno": {"PYTHONDONTWRITEBYTECODE": "1"}}, objetivo)
    finally:
        for f, contenido in original.items():
            ruta = RAIZ / f
            if not ruta.is_file() or ruta.read_bytes() != contenido:
                ruta.write_bytes(contenido)
                tocados.append(f)
    return r, tocados


def _otro_arbol(cwd: str) -> Path | None:
    """La raíz del worktree en el que trabaja Claude, si no es esta.

    Un agente con su propio worktree dispara los hooks de la carpeta principal: sin esto
    se comprobaría el árbol equivocado, y saldría verde. Solo vale un worktree de este
    repositorio, porque se va a ejecutar su verificador.
    """
    if not cwd or not Path(cwd).is_dir():
        return None
    raiz = _git_linea("rev-parse", "--show-toplevel", en=Path(cwd))
    if not raiz or Path(raiz).resolve() == RAIZ:
        return None
    comun = ("rev-parse", "--path-format=absolute", "--git-common-dir")
    mismo = _git_linea(*comun, en=Path(cwd)) == _git_linea(*comun)
    return Path(raiz) if mismo and (Path(raiz) / ".claude/scripts/verificar.py").is_file() else None


def _avisa_al_humano(cfg: dict) -> None:
    """Una vez por cambio: un arreglo pequeño no pasa por el cierre, que es quien lo dice."""
    estado, head, cambio = _lee_estado(), _git_linea("rev-parse", "HEAD"), tocados()
    antes = estado.get("_avisado", {})
    dichos = antes.get("rutas", []) if antes.get("head") == head else []
    criticas = [f for f in criticas_tocadas(cfg, cambio) if f not in dichos]
    config = [f for f in config_tocada(cambio) if f not in dichos]
    avisos = []
    if criticas:
        avisos.append("Este cambio toca código crítico: " + ", ".join(criticas[:10])
                      + ". Antes del commit pide una revisión, si no la ha tenido.")
    if config:
        avisos.append("Este cambio toca lo que se comprueba: " + ", ".join(config[:10])
                      + ". Mira que no sea para que pase algo que está mal.")
    if avisos:
        print(json.dumps({"systemMessage": "\n".join(avisos)}, ensure_ascii=False))
        ESTADO.mkdir(parents=True, exist_ok=True)
        _guarda_estado({**estado, "_avisado": {"head": head, "rutas": [*dichos, *criticas, *config]}})


def como_hook() -> int:
    """Hook Stop y SubagentStop. En rojo, devuelve el error a Claude una vez. Si al volver
    a parar sigue en rojo, no insiste: se lo dice al humano y deja parar."""
    crudo = sys.stdin.buffer.read()
    try:
        entrada = json.loads(crudo.decode("utf-8", "replace").lstrip("\ufeff"))
    except ValueError:
        entrada = {}
    if otro := _otro_arbol(entrada.get("cwd") or ""):
        return subprocess.run([sys.executable, str(otro / ".claude/scripts/verificar.py"), "--hook"],
                              input=crudo, cwd=otro).returncode
    try:
        cfg = lee_config()
        if not cfg["paso"]:
            return 0
        verde, informe = (verifica(cfg, cierre=False, sin_cache=False) if hay_cambios_de_codigo()
                          else (True, ""))
        if verde and entrada.get("hook_event_name") != "SubagentStop":
            _avisa_al_humano(cfg)
    except ConfigError as e:
        print(json.dumps({"systemMessage": f"No se ha podido verificar: {e}"}, ensure_ascii=False))
        return 0
    if verde:
        return 0
    if entrada.get("stop_hook_active"):
        print(json.dumps({"systemMessage": "La verificación sigue en ROJO:\n" + informe},
                         ensure_ascii=False))
        return 0
    print(json.dumps({"decision": "block", "reason": (
        "La verificación rápida está en rojo:\n" + informe + "\n\nArregla la causa, no la "
        "comprobación. Si el rojo es a propósito o no puedes arreglarlo, dile al humano qué "
        "falla y por qué, y para.")}, ensure_ascii=False))
    return 0


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Verifica el proyecto según verificar.toml")
    ap.add_argument("--cierre", action="store_true", help="todo, más specs y mutantes")
    ap.add_argument("--sin-cache", action="store_true", help="repite aunque nada haya cambiado")
    ap.add_argument("--base", help="rama o commit con el que se compara; por defecto, donde "
                                   "se separó esta rama, o HEAD en la principal")
    ap.add_argument("--hook", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.hook:
        return como_hook()
    try:
        cfg = lee_config()
        if not cfg["paso"]:
            raise ConfigError("verificar.toml no tiene ningún paso: no se ha comprobado nada")
        base, aviso = base_del_cambio(args.base) if args.cierre else ("HEAD", "")
        verde, informe = verifica(cfg, args.cierre, args.sin_cache, base, aviso)
    except ConfigError as e:
        print(f"ERROR  {e}")
        return 2
    print(informe)
    print("\nVERDE" if verde else "\nROJO")
    return 0 if verde else 1


if __name__ == "__main__":
    sys.exit(main())
