#!/usr/bin/env python3
"""PreToolUse (Bash|PowerShell): bloquea comandos que pueden sacar un secreto,
saltarse los hooks de git o hacer algo sin vuelta atras.

Los permisos `deny` de settings.json cubren Read/Grep/Edit, pero para la
shell solo comparan prefijos de texto: `type backend\\.env`, `Get-Content`
o `$env:MI_TOKEN` los esquivan. Este hook mira el comando entero.

Los nombres de los secretos salen de `.env.example` (los nombres que
documenta, nunca valores), para que no haya una segunda lista que se
desincronice.

Si el proyecto anade un pre-commit (p. ej. un escaner de secretos), es la
ultima puerta antes de que un secreto exista en un commit: `--no-verify`,
`commit -n` o cambiar `core.hooksPath` lo apagan sin dejar rastro (idea del
hook block-no-verify de ECC).

Y lo que no tiene vuelta atras (idea de safety-guard de ECC): reescribir la
historia (.claude/rules/flujo.md, Reglas duras) y matar procesos por nombre. Leccion del
piloto: un `taskkill /IM node.exe` mato todos los node de la maquina.

Y antes de vaciar una base de datos, pregunta (borra_datos).

Exit 2 = bloqueado; el motivo va por stderr y lo lee el agente.
"""
import json
import os
import re
import shlex
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
_ENV = re.compile(r"(?<![\w-])\.env(?!\.example\b)(?!\w)")
_BUSCADORES = {"grep", "egrep", "fgrep", "rg"}


# Nombres de .env.example que no guardan nada secreto. Los que llevan PUBLIC_ o VITE_
# acaban dentro de la web que ve cualquiera. Ante la duda, un nombre es secreto.
_NO_ES_SECRETO = re.compile(r"(NEXT_PUBLIC|EXPO_PUBLIC|PUBLIC|VITE|REACT_APP)_\w+|(\w+_)?(PORT|HOST|HOSTNAME|ENV"
                            r"|ENVIRONMENT|DEBUG|LOG_LEVEL|TZ|TIMEZONE|LANG|LOCALE|REGION)", re.I)


def _secretos() -> tuple[str, ...]:
    try:
        # replace: solo importan los nombres, y un acento en ANSI no debe tumbar el hook.
        texto = (RAIZ / ".env.example").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ()
    nombres = re.findall(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=", texto, re.M)
    return tuple(n for n in nombres if not _NO_ES_SECRETO.fullmatch(n))


# El cuerpo de un heredoc es texto (codigo que se escribe o se pasa a un
# interprete), no comandos. Leccion: `print(fn(env))` o `; env |` dentro de
# un `python - <<EOF` se leian como volcado del entorno.
_HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?^\s*\2\s*$", re.M | re.S)

_VUELCA = re.compile(r"printenv|env|set|export -p")
_VOLCADOS = [
    re.compile(r"(\$\(|`)\s*(printenv|env|set|export\s+-p)\s*(\)|`)"),
    re.compile(r"\b(Get-ChildItem|gci|dir|ls|Get-Item|gi)\s+env:", re.I),
    re.compile(r"\[Environment\]::GetEnvironmentVariables", re.I),
]


def _reglas() -> list[tuple[re.Pattern[str], str]]:
    reglas = []
    nombres = "|".join(_secretos())
    if nombres:
        reglas += [
            # Expandir el valor: $X, ${X}, $env:X, %X%.
            (re.compile(rf"(\$\{{?|\$env:|%)({nombres})\b", re.I),
             "expande el valor de un secreto"),
            (re.compile(rf"(environ|getenv|process\.env)\W+({nombres})\b", re.I),
             "lee el valor de un secreto desde codigo"),
        ]
    return reglas


_COMMIT = re.compile(r"(^|[;&|]\s*)git(\.exe)?\s+([^;&|\n]*?\s)?commit\b")
_MENSAJE = re.compile(r"(\s-m\s*)(@'(?s:.*?)\n'@|\"(\\.|[^\"\\])*\"|'[^']*')")


def _sin_mensaje_de_commit(comando: str) -> str:
    """`git commit -m "no leer .env"` habla de un .env, no lo lee.

    Leccion (primera prueba de la plantilla): el commit que anadia este hook
    se bloqueo a si mismo. Solo se quitan el texto de -m y el cuerpo de un
    heredoc (`-F - <<EOF`); `git commit -F .env` sigue bloqueado.
    """
    if not _COMMIT.search(comando):
        return comando
    return _MENSAJE.sub(r"\1''", _HEREDOC.sub(r"\3", comando))


def _sin_comentarios(comando: str) -> str:
    """Quita los `# ...` de fuera de comillas y deja el salto de linea.

    Leccion: shlex se come tambien el salto, y corta en un `#` a mitad de palabra: el
    `git reset --hard` de la linea siguiente no lo veia nadie.
    """
    salida, comilla, i = [], "", 0
    while i < len(comando):
        c = comando[i]
        if c == "\\" and comilla != "'":
            salida.append(comando[i:i + 2])
            i += 2
            continue
        if comilla:
            comilla = "" if c == comilla else comilla
        elif c in "'\"":
            comilla = c
        elif c == "#" and (i == 0 or comando[i - 1] in " \t\n;&|("):
            while i < len(comando) and comando[i] != "\n":
                i += 1
            continue
        salida.append(c)
        i += 1
    return "".join(salida)


def _tramos(comando: str) -> list[list[str]] | None:
    """Por tokens, no por texto: un mensaje de commit que cite un comando pasa.

    None si hay comillas sin cerrar; quien llama mira el texto entero.
    """
    try:
        # La linea nueva separa comandos, salvo dentro de comillas.
        lexer = shlex.shlex(_sin_comentarios(_HEREDOC.sub(r"\3", comando)), posix=True,
                            punctuation_chars="();<>|&\n")
        lexer.whitespace = " \t\r"
        lexer.whitespace_split = True
        lexer.commenters = ""
        tokens = list(lexer)
    except ValueError:
        return None
    tramos, tramo = [], []
    for t in tokens + [";"]:
        if t and set(t) <= set(";&|()\n"):
            if tramo:
                tramos.append(tramo)
            tramo = []
        else:
            tramo.append(t)
    return tramos


def _ruta(base: Path, texto: str) -> Path:
    # En Git Bash, C:\Users se escribe /c/Users.
    if os.name == "nt":
        texto = re.sub(r"^/([a-zA-Z])(?=/|$)", r"\1:", texto)
    return base / Path(texto).expanduser()


def _con_carpeta(tramos: list[list[str]], base: Path):
    """Cada tramo con la carpeta en la que corre: `cd app && git checkout a.py`."""
    for tramo in tramos:
        yield tramo, base
        if tramo[0].lower() in ("cd", "set-location", "pushd") and len(tramo) == 2:
            # Si no existe, el `cd` falla y lo siguiente corre donde estaba.
            base = _ruta(base, tramo[1]) if _ruta(base, tramo[1]).is_dir() else base


def _es_redireccion(t: str) -> bool:
    return bool(t) and set(t) <= set("<>&")


def _sin_lo_que_es_texto(tramo: list[str], base: Path) -> list[str]:
    """`grep "x.env" notas.txt` y `echo ".env" >> .gitignore` hablan de un .env, no lo
    abren. Se quita el patron o el mensaje, salvo que lleve dentro otro comando."""
    def inerte(t: str) -> bool:
        return "$(" not in t and "`" not in t

    orden = Path(tramo[0]).stem.lower()
    if orden in ("echo", "printf", "write-output", "write-host"):
        i = next((n for n, t in enumerate(tramo) if _es_redireccion(t)), len(tramo))
        return [t for t in tramo[:i] if not inerte(t)] + tramo[i:]
    if orden in ("ls", "test", "[", "stat", "test-path") or tramo[:2] == ["git", "check-ignore"]:
        return [t for t in tramo if not inerte(t)]  # miran si esta, no lo que dice
    if orden == "gh":
        return [t for t in tramo if " " not in t or not inerte(t)]  # titulos y descripciones
    if orden in ("cp", "copy", "copy-item"):
        # Estrenar el .env desde su plantilla no ensena nada. Si ya existe, lo pisaria.
        args = [t for t in tramo[1:] if not t.startswith("-")]
        if (len(args) == 2 and Path(args[0]).name == ".env.example" and Path(args[1]).name == ".env"
                and ("-n" in tramo or not _ruta(base, args[1]).exists())):
            return []
    n = 2 if tramo[:2] == ["git", "grep"] else 1 if orden in _BUSCADORES else 0
    # Con -e/-f/--regexp/--file el patron va en la opcion y el primer posicional ya es
    # un fichero. Leccion: `grep -e. .env` quitaba el .env.
    if n and not any(re.match(r"-[^-]*[ef]|--(regexp|file)\b", t) for t in tramo[n:]):
        i = next((i for i, t in enumerate(tramo) if i >= n and not t.startswith("-")), None)
        if i is not None and inerte(tramo[i]):
            return tramo[:i] + tramo[i + 1:]
    return tramo


_EXCLUYE = re.compile(r"--exclude(-dir)?[= ]\S+")


def _lo_que_no_es_texto(comando: str, base: Path) -> list[str]:
    """El comando a trozos, sin mensajes ni patrones de busqueda."""
    limpio = _EXCLUYE.sub("", _sin_mensaje_de_commit(comando))
    # `type backend\\.env`: la barra de Windows no debe perderse al trocear.
    limpio = re.sub(r"\\(?=[\w.])", "/", limpio)
    tramos = _tramos(limpio)
    if tramos is None or re.search(r"\bxargs\b", limpio):
        return [limpio]
    # Un heredoc puede ser codigo que lo lea: se mira entero.
    textos = [m.group(0) for m in _HEREDOC.finditer(limpio)]
    return textos + [" ".join(_sin_lo_que_es_texto(t, b)) for t, b in _con_carpeta(tramos, base)]


_PESADAS = {"node_modules", ".git", ".venv", "venv", "dist", "build", "target", "__pycache__"}


def _hay_un_env(carpeta: Path, hondo: int = 4) -> bool:
    try:
        hijos = list(os.scandir(carpeta))
    except OSError:
        return False
    return (any(h.name.startswith(".env") and not h.name.endswith(".example") and h.is_file() for h in hijos)
            or (hondo > 0 and any(_hay_un_env(Path(h.path), hondo - 1) for h in hijos
                                  if h.name not in _PESADAS and h.is_dir(follow_symlinks=False))))


def _busca_dentro_de_un_env(comando: str, base: Path) -> bool:
    """`grep -r CLAVE .` y `gci -Recurse | Select-String CLAVE` no nombran ningun .env,
    pero ensenan sus lineas."""
    previo: list[str] = []
    for tramo, aqui in _con_carpeta(_tramos(comando) or [], base):
        orden, rutas = Path(tramo[0]).stem.lower(), None
        opciones = [t for t in tramo[1:] if t.startswith("-")]
        if orden in ("grep", "egrep", "fgrep"):
            if (any(re.fullmatch(r"-[a-zA-Z]*[rR][a-zA-Z]*|--(dereference-)?recursive", o) for o in opciones)
                    and not any(o.startswith("--include") or ".env" in o for o in opciones)):
                rutas = [t for t in tramo[1:] if not t.startswith("-")]
                if not any(re.match(r"-[a-zA-Z]*[ef]|--(regexp|file)\b", o) for o in opciones):
                    rutas = rutas[1:]
        elif orden in ("select-string", "sls") and previo:
            bajos = [t.lower() for t in previo]
            if (Path(bajos[0]).stem in ("get-childitem", "gci", "ls", "dir") and {"-recurse", "-r", "-s"} & set(bajos)
                    and not {"-filter", "-include", "-exclude"} & set(bajos)):
                rutas = [t for t in previo[1:] if not t.startswith("-")]
        if rutas is not None and any(_hay_un_env(_ruta(aqui, r)) for r in rutas or ["."]):
            return True
        previo = tramo
    return False


def _vuelca_el_entorno(comando: str) -> bool:
    # Con la marca sin comillas, bash expande $X dentro del heredoc: las reglas de
    # secretos siguen mirando el comando entero.
    if any(p.search(_HEREDOC.sub(r"\3", comando)) for p in _VOLCADOS):
        return True
    for tramo in _tramos(comando) or [linea.split() for linea in comando.splitlines()]:
        i = next((n for n, t in enumerate(tramo) if _es_redireccion(t)), len(tramo))
        if _VUELCA.fullmatch(" ".join(tramo[:i])):
            return True
    return False


def motivo(comando: str, base: Path | None = None) -> str | None:
    base = base or RAIZ
    trozos = _lo_que_no_es_texto(comando, base)
    # Cualquier fichero .env (tambien .env-prod) salvo la plantilla
    # .env.example. `.venv` no casa: el punto va delante de la v, no de la e.
    if any(_ENV.search(t) for t in trozos):
        return "toca un fichero .env (solo .env.example es legible)"
    if _busca_dentro_de_un_env(comando, base):
        return ("busca tambien dentro de un .env. Usa la herramienta Grep o `git grep`, "
                "que se lo saltan, o anade --exclude='.env*'")
    if _vuelca_el_entorno(comando):
        return "vuelca todas las variables de entorno"
    for patron, texto in _reglas():
        # $X se expande aunque este en un patron; leerlo desde codigo, no.
        if any(patron.search(t) for t in ([comando] if "expande" in texto else trozos)):
            return texto
    return None


def salta_el_pre_commit(comando: str) -> bool:
    tramos = _tramos(comando)
    if tramos is None:
        # Comillas sin cerrar: se mira el texto entero, aunque sobre-bloquee.
        return bool(re.search(r"--no-verify|core\.hookspath", comando, re.I))
    return any(_tramo_salta(t) for t in tramos)


def _es_git(tramo: list[str]) -> bool:
    return Path(tramo[0]).stem.lower() not in ("echo", "printf") and "git" in (Path(t).stem.lower() for t in tramo[:3])


_CON_VALOR = {"-c", "-C", "--git-dir", "--work-tree", "--namespace"}


def _orden_git(tramo: list[str]) -> tuple[str, list[str], bool]:
    """(suborden, sus argumentos, si llevaba opciones delante).

    Se mira la suborden y no el tramo entero: `git log --grep rebase` no rebasa.
    """
    i = next(n for n, t in enumerate(tramo[:3]) if Path(t).stem.lower() == "git") + 1
    inicio = i
    while i < len(tramo) and tramo[i].startswith("-"):
        i += 2 if tramo[i] in _CON_VALOR else 1
    return (tramo[i].lower() if i < len(tramo) else ""), tramo[i + 1:], i > inicio


def _reescribe_historia(orden: str, args: list[str]) -> bool:
    if "--abort" in args:
        return False
    if orden == "push":
        # `+rama` es un --force para esa rama; `:rama` la borra.
        return any(re.fullmatch(r"-[a-zA-Z]*[fd][a-zA-Z]*|--delete|--mirror", a)
                   or a.startswith(("--force", "+", ":")) for a in args)
    return (orden in ("rebase", "filter-branch", "filter-repo")
            or (orden == "commit" and "--amend" in args))


def git_disfrazado(comando: str) -> bool:
    """`git -C otra push` no casa con los permisos `ask` de settings.json, que comparan
    como empieza el comando. Aqui se pregunta igual."""
    for tramo in _tramos(comando) or []:
        if _es_git(tramo):
            orden, _, opciones = _orden_git(tramo)
            if opciones and orden in ("commit", "push"):
                return True
    return False


def destructivo(comando: str, base: Path | None = None) -> str | None:
    tramos = _tramos(comando)
    if tramos is None:
        tramos = [comando.split()]
    previo: list[str] = []
    for tramo, aqui in _con_carpeta(tramos, base or RAIZ):
        bajos = [t.lower() for t in tramo]
        orden = Path(bajos[0]).stem
        if (orden in ("pkill", "killall")
                or (orden == "taskkill" and {"/im", "//im", "-im"} & set(bajos))
                or (orden in ("stop-process", "spps") and "-name" in bajos)
                # `Get-Process node | Stop-Process`
                or (orden in ("stop-process", "spps", "kill") and previo
                    and Path(previo[0]).stem in ("get-process", "gps", "ps")
                    and "-id" not in previo)):
            return ("mata procesos por nombre (todos los de la maquina, no solo "
                    "los tuyos). Paralo por el PID que arrancaste")
        if _es_git(tramo) and _reescribe_historia(*_orden_git(tramo)[:2]):
            return ("reescribe la historia de git (--amend, push --force, rebase, "
                    "filter-branch): el historial es la unica traza de como cambio cada spec")
        if _es_git(tramo) and _descarta_cambios(*_orden_git(tramo)[:2], aqui):
            return ("descarta cambios sin commitear: el trabajo de la feature vive "
                    "sin commitear hasta que el humano commitea. Restaura desde tu copia")
        previo = bajos
    return None


def _descarta_cambios(orden: str, t: list[str], base: Path) -> bool:
    """reset --hard, checkout/restore de ficheros, switch -f, clean -f, stash drop/clear
    y quitar a la fuerza un worktree, que es donde trabaja otro agente.

    Leccion del piloto: un agente comprobo un rojo "restaurando bridge.py de
    HEAD", que borra todo lo que las IT anteriores cambiaron en ese fichero.
    """
    forzado = any(re.fullmatch(r"-[a-zA-Z]*f[a-zA-Z]*|--force", x) for x in t)
    if orden == "reset":
        return "--hard" in t
    if orden == "checkout":
        # `git checkout src/a.py` o `git checkout src`, sin el --, tambien lo pisan.
        return ("--" in t or "." in t or forzado
                or (not {"-b", "-B"} & set(t) and any(_ruta(base, x).exists() for x in t)))
    if orden == "switch":
        return forzado or "--discard-changes" in t
    if orden == "restore":
        return "--worktree" in t or "-W" in t or not ("--staged" in t or "-S" in t)
    if orden == "clean":
        return forzado and not any(re.fullmatch(r"-[a-zA-Z]*n[a-zA-Z]*|--dry-run", x) for x in t)
    if orden == "worktree":
        return "remove" in t and forzado
    return orden == "stash" and ("drop" in t or "clear" in t)


_CLIENTES_BD = {"psql", "mysql", "mariadb", "sqlite3", "sqlcmd", "duckdb", "clickhouse-client",
                "cockroach", "usql", "pgcli", "mycli"}
_SQL_BORRA = re.compile(
    r"\bdrop\s+(table|database|schema|view|index|column)\b|\btruncate\b"
    r"|\bdelete\s+from\s+[^\s;]+(?![^;]*\bwhere\b)"
    r"|\bupdate\s+[^\s;]+\s+set\b(?![^;]*\bwhere\b)", re.I)
_ORDEN_BORRA = re.compile(
    r"\bdropdb\b|\bprisma\s+migrate\s+reset\b|\bprisma\s+db\s+push\b.*--force-reset"
    r"|\bsupabase\s+db\s+reset\b|\b(rails|rake)\s+db:(drop|reset|purge)\b"
    r"|\bdocker(-|\s+)compose\b.*\bdown\b.*\s(-v|--volumes)\b|\bdocker\s+volume\s+(rm|prune)\b"
    r"|\bmanage\.py\s+flush\b|\bredis-cli\b.*\bflush(all|db)\b", re.I)
_SOLO_TEXTO = {"echo", "printf", "cat", "grep", "egrep", "rg", "git", "gh"}


def borra_datos(comando: str) -> bool:
    """SQL destructivo hacia un cliente de base de datos, o una orden que la vacia.

    Solo si hay un cliente en el comando: `grep "DROP TABLE"` o escribir una
    migracion no borra nada. ATAJO: no ve lo que hay dentro de un fichero
    (`psql -f x.sql`) ni lo que hace un script · la proteccion de verdad es que el
    agente no tenga credenciales de produccion.
    """
    tramos = _tramos(comando)
    if tramos is None:
        tramos = [comando.split()]
    if any(Path(t).stem.lower() in _CLIENTES_BD for tramo in tramos for t in tramo
           if Path(tramo[0]).stem.lower() not in _SOLO_TEXTO):
        if _SQL_BORRA.search(comando):
            return True
    return any(_ORDEN_BORRA.search(" ".join(tramo)) for tramo in tramos
               if Path(tramo[0]).stem.lower() not in _SOLO_TEXTO)


def _tramo_salta(tramo: list[str]) -> bool:
    if not _es_git(tramo):
        return False
    bajos = [t.lower() for t in tramo]
    orden, args, _ = _orden_git(tramo)
    # `-anm` lleva la -n dentro; en `-mn`, la n ya es el mensaje.
    if "--no-verify" in bajos or (orden == "commit" and any(
            re.match(r"-[^-mFCctSu]*n", a) for a in args)):
        return True
    if "core.hookspath" in bajos and ("--unset" in bajos or "--unset-all" in bajos):
        return True
    for i, t in enumerate(bajos):
        valor = None
        if t.startswith("core.hookspath="):
            valor = t.split("=", 1)[1]
        elif t == "core.hookspath" and i + 1 < len(bajos):
            valor = bajos[i + 1]
        if valor is not None and valor.strip("/\\") != ".githooks":
            return True
    return False


def main() -> int:
    try:
        # lstrip: algunas shells de Windows anteponen un BOM al reenviar stdin.
        # Bytes en UTF-8: en Windows sys.stdin decodifica con la pagina ANSI.
        entrada = json.loads(sys.stdin.buffer.read().decode("utf-8", "replace").lstrip("﻿"))
        comando = (entrada.get("tool_input") or {}).get("command") or ""
        if entrada.get("tool_name") == "PowerShell":
            comando = comando.replace("\\", "/")  # ahi separa carpetas; en bash, escapa
        # Donde se ejecuta: con worktrees no es la raiz de este fichero.
        base = Path(entrada.get("cwd") or RAIZ)
    except (ValueError, AttributeError):
        # Falla cerrado: una entrada que no se entiende no se da por segura.
        print("Bloqueado por .claude/hooks/guard_shell.py: entrada del hook ilegible.",
              file=sys.stderr)
        return 2
    if salta_el_pre_commit(comando):
        print("Bloqueado por .claude/hooks/guard_shell.py: el comando se salta "
              "los hooks de git (--no-verify, commit -n o un core.hooksPath "
              "distinto de .githooks). Si un hook falla, arregla la causa; si "
              "sobra, lo decide el humano.", file=sys.stderr)
        return 2
    peligro = destructivo(comando, base)
    if peligro:
        print(f"Bloqueado por .claude/hooks/guard_shell.py: el comando {peligro}. "
              "Si de verdad hace falta, lo ejecuta el humano.", file=sys.stderr)
        return 2
    razon = motivo(comando, base)
    if razon is None:
        # Pregunta en vez de bloquear: el hook no sabe si la base de datos es la de
        # pruebas, y vaciar esa es lo normal.
        pregunta = ("Este comando borra o reescribe datos de una base de datos entera o de una "
                    "tabla. Comprueba a cual se conecta antes de aprobarlo."
                    if borra_datos(comando) else
                    "Los commits y los push los apruebas tu." if git_disfrazado(comando) else None)
        if pregunta:
            print(json.dumps({"hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "ask",
                "permissionDecisionReason": pregunta,
            }}))
        return 0
    print(f"Bloqueado por .claude/hooks/guard_shell.py: el comando {razon}. "
          "Los secretos no pasan por el contexto de un agente "
          "(.claude/rules/flujo.md, Reglas duras). No pidas el valor: si el "
          "comando hace falta, dile al humano cual es, para que lo ejecute el.",
          file=sys.stderr)
    return 2


if __name__ == "__main__":
    # Python sale con 1 si algo revienta, y Claude Code solo bloquea con 2.
    try:
        codigo = main()
    except Exception as e:
        print(f"Bloqueado por .claude/hooks/guard_shell.py: el hook ha fallado "
              f"({type(e).__name__}). Avisa al humano.", file=sys.stderr)
        codigo = 2
    sys.exit(codigo)
