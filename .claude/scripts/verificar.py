#!/usr/bin/env python3
"""El único comando de verificación. Lee los pasos de verificar.toml.

    bash .claude/verificar.sh             pasos rápidos
    bash .claude/verificar.sh --cierre    todo, más specs y mutantes
    ... --sin-cache                       repite aunque nada haya cambiado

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
LINEAS_DE_ERROR = 40
# Lo que no es código no invalida un paso que no dice qué mira.
NO_ES_CODIGO = ("**/*.md", ".claude/**")
TESTS = ("tests/**", "test/**", "**/tests/**", "**/__tests__/**", "**/test_*",
         "**/*_test.*", "**/*.test.*", "**/*.spec.*")


class ConfigError(Exception):
    pass


# --- ficheros ---------------------------------------------------------------

def _git(*args: str) -> list[str]:
    r = subprocess.run(["git", *args], cwd=RAIZ, capture_output=True)
    if r.returncode:
        raise ConfigError("git " + " ".join(args) + ": " + r.stderr.decode("utf-8", "replace").strip())
    return [p for p in r.stdout.decode("utf-8", "replace").split("\0") if p]


def todos() -> list[str]:
    return sorted({p for p in _git("ls-files", "-co", "--exclude-standard", "-z")
                   if (RAIZ / p).is_file()})


def cambiados() -> list[str]:
    """Lo distinto de HEAD, con los ficheros nuevos. Sin commits, todo."""
    try:
        distintos = _git("diff", "--name-only", "--relative", "-z", "HEAD")
    except ConfigError:
        return todos()
    nuevos = _git("ls-files", "-o", "--exclude-standard", "-z")
    return sorted({p for p in distintos + nuevos if (RAIZ / p).is_file()})


def hay_cambios_de_codigo() -> bool:
    """También cuenta borrar un fichero, que cambiados() no devuelve."""
    try:
        distintos = _git("diff", "--name-only", "--relative", "-z", "HEAD")
    except ConfigError:
        return True
    distintos += _git("ls-files", "-o", "--exclude-standard", "-z")
    return any(not casa(p, NO_ES_CODIGO) for p in distintos)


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

def lee_config() -> dict:
    try:
        cfg = tomllib.loads(CONFIG.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ConfigError("falta verificar.toml") from None
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f"verificar.toml no se puede leer: {e}") from None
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


def revisa_specs(cfg: dict) -> list[str]:
    """Cada requisito de specs/ lo cita algún test, y ningún test cita uno que
    no existe. Así una spec que se queda vieja se pone en rojo.

    Comprueba que el test existe, no que sea bueno: eso lo mira el revisor.
    """
    ficheros = todos()
    requisitos: dict[tuple[str, int], tuple[str, str]] = {}
    fallos = []
    for f in ficheros:
        if not casa(f, ["specs/**/*.md"]) or Path(f).name.startswith("_"):
            continue
        for prefijo, num, resto in _REQUISITO.findall((RAIZ / f).read_text(encoding="utf-8")):
            clave = (prefijo, int(num))
            if clave in requisitos:
                fallos.append(f"{prefijo}-{num} está dos veces: {requisitos[clave][0]} y {f}")
            requisitos[clave] = (f, resto)
    if not requisitos:
        return fallos
    prefijos = "|".join(sorted({p for p, _ in requisitos}, key=len, reverse=True))
    # Vale RACHA-3 en un texto y racha_3 en el nombre de una función.
    cita = re.compile(rf"(?<![A-Za-z0-9])({prefijos})[-_](\d+)(?!\d)", re.I)
    globs = cfg.get("specs", {}).get("tests", TESTS)
    citados: dict[tuple[str, int], str] = {}
    for f in ficheros:
        # .claude/ trae sus propios tests, con requisitos de ejemplo.
        if casa(f, globs) and not casa(f, NO_ES_CODIGO):
            for prefijo, num in cita.findall((RAIZ / f).read_text(encoding="utf-8", errors="replace")):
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
    return fallos


# --- orquestación -----------------------------------------------------------

def verifica(cfg: dict, cierre: bool, sin_cache: bool) -> tuple[bool, str]:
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
    with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as hilos:
        tareas = [(p, h, hilos.submit(ejecuta, p, [])) for p, h in pendientes]
        for p, h, tarea in tareas:
            r = tarea.result()
            if r["ok"]:
                estado[p["nombre"]] = {"huella": h}
                informe.append(f"OK     {p['nombre']} ({r['segundos']:.1f} s)")
            else:
                verde = False
                estado.pop(p["nombre"], None)
                informe.append(f"FALLA  {p['nombre']} ({r['segundos']:.1f} s) · entero en "
                               f".claude/.verificar/{p['nombre']}.log\n{_sangra(r['final'])}")
    if cierre:
        fallos = revisa_specs(cfg)
        verde = verde and not fallos
        informe.append("FALLA  specs\n" + _sangra("\n".join(fallos)) if fallos else "OK     specs")
        tocadas = [f for f in cambiados() if casa(f, cfg.get("criticas", {}).get("rutas", []))]
        informe.append("NIVEL  crítico: toca " + ", ".join(tocadas) if tocadas
                       else "NIVEL  no toca rutas críticas")
        # Al final y en serie: hay herramientas que mutan el fichero en su sitio,
        # y con los tests en paralelo darían resultados falsos.
        for p in (p for p in cfg["paso"] if p["cuando"] == "mutantes"):
            informe.append(_mutantes(p, estado, verde, sin_cache))
    _guarda_estado(estado)
    return verde, "\n".join(informe)


def _mutantes(p: dict, estado: dict, verde: bool, sin_cache: bool) -> str:
    """Informa, no bloquea: un superviviente es una pregunta, no un fallo."""
    objetivo = [f for f in cambiados() if casa(f, p["mira"])]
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
            f"si falta un test\n{_sangra(previo['final'])}")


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


def como_hook() -> int:
    """Hook Stop. En rojo, devuelve el error a Claude una vez. Si al volver a
    parar sigue en rojo, no insiste: se lo dice al humano y deja parar."""
    try:
        entrada = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace").lstrip("\ufeff"))
    except ValueError:
        entrada = {}
    try:
        cfg = lee_config()
        if not cfg["paso"] or not hay_cambios_de_codigo():
            return 0
        verde, informe = verifica(cfg, cierre=False, sin_cache=False)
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
    ap.add_argument("--hook", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.hook:
        return como_hook()
    try:
        cfg = lee_config()
        if not cfg["paso"]:
            raise ConfigError("verificar.toml no tiene ningún paso: no se ha comprobado nada")
        verde, informe = verifica(cfg, args.cierre, args.sin_cache)
    except ConfigError as e:
        print(f"ERROR  {e}")
        return 2
    print(informe)
    print("\nVERDE" if verde else "\nROJO")
    return 0 if verde else 1


if __name__ == "__main__":
    sys.exit(main())
