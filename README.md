# Plantilla: trabajar por specs con Claude Code

Acuerdas **qué** debe hacer el software y queda escrito. Claude lo construye, una máquina
comprueba que los tests pasan y que ningún requisito se queda sin el suyo, y un revisor que no
ha visto el proceso compara el código con lo acordado.

El porqué de cada decisión, con sus fuentes, está en [docs/por-que.md](docs/por-que.md).

## Cómo es un día normal

```
/spec  ──►  tu sí  ──►  /construir  ──►  verificación  ──►  una revisión  ──►  tu commit
```

1. **"Quiero que se pueda congelar la racha un día"**. Claude te pregunta lo ambiguo, edita
   `specs/rachas.md` y te enseña qué cambia. Dices que sí o corriges.
2. **`/construir`**. Escribe cada test, lo ve fallar y lo pone en verde. Al terminar pasa la
   verificación completa, usa el programa una vez como lo harías tú, y un revisor que no ha visto el proceso lo compara con la spec.
3. Te enseña el resultado, qué lo demuestra y qué **no** se ha comprobado. Commit.

Los arreglos pequeños se piden sin más, sin spec ni revisor. Si cierras a medias, al volver
Claude ya sabe por dónde ibas. Y si un cambio sale mal, `git revert` de su commit se lleva a
la vez la spec, los tests y el código, porque van juntos.

| Escribe | Para |
|---|---|
| `/arranque` | empezar un proyecto nuevo |
| `/migrar` | traer un proyecto que ya existe, con sus specs y sus trampas |
| `/spec` | acordar un cambio en lo que hace el software |
| `/construir` | construirlo, o seguir donde se quedó |
| `/en-paralelo` | construir a la vez cambios que no se tocan (opcional, ver abajo) |
| `/auditar` | revisar la seguridad de todo el repositorio: con datos de otros o dinero, y antes de publicar |
| `/trampa` | algo falla en silencio: que no vuelva a pasar |
| `/direccion-visual` | decidir el aspecto antes de la primera pantalla |

## Varios cambios a la vez, solo si quieres

Lo normal es **un cambio, una sesión**, y así funciona todo si no dices nada. Claude no puede
lanzar `/en-paralelo` por su cuenta.

Compensa cuando tienes de 2 a 4 cambios que no comparten ficheros ni dependen uno de otro, y
te sobra límite de uso. Claude comprueba que se pueden separar, te pregunta todo junto al
principio y **te deja elegir cuántos van a la vez**. Cada uno se construye en su copia del
repositorio, y se juntan de uno en uno, con tu sí y la verificación completa entre medias.
Si se te acaba el límite a mitad, lo hecho sigue en su copia y se termina otro día.

No compensa con cambios pequeños, si uno necesita al otro o si vas justo de sesión.

## Dónde está cada cosa

| Pregunta | Fichero |
|---|---|
| ¿Qué hace el software? | `specs/<capacidad>.md` ([ejemplo](specs/_ejemplo.md)) |
| ¿Qué estamos haciendo y qué viene después? | `PLAN.md` |
| ¿Por qué es así? | `docs/decisiones.md` |
| ¿Cómo se arranca y se comprueba? | `CLAUDE.md` y `verificar.toml` |

Nada más se mantiene a mano. Lo que pasó antes está en git.

## La verificación

```
bash .claude/verificar.sh             lo rápido (también corre sola cuando Claude para)
bash .claude/verificar.sh --cierre    todo, más specs y mutantes
```

- Lo que ya está en verde no se repite hasta que cambia el código.
- `--cierre` falla si un requisito no tiene test o si un test cita uno que ya no existe.
- Los mutantes corren solo sobre las rutas críticas que cambian. Informan, no bloquean.
- En la rama principal, "el cambio" es lo que no tiene commit. En otra rama, lo que lleva
  desde el último commit revisado (`Revision: 1` o `2`) o desde que se separó. Para comparar con otra cosa, `--base <rama o commit>`.
- Los pasos corren a la vez. Si dos comparten puerto o base de datos, ponles `solo = true`.
- Si usas GitHub, `/arranque` copia un flujo que pasa este mismo cierre en cada pull request.

| Sale | Significa |
|---|---|
| `OK` / `IGUAL` | en verde ahora / en verde desde antes, sin cambios |
| `FALLA` | en rojo: hay que arreglarlo |
| `MIRA` | no bloquea, pero decide tú: mutantes que ningún test ha notado, tests saltados, o un cambio en lo que se comprueba |
| `NADA` / `ESPERA` | los mutantes no hacen falta / esperan a que lo demás esté en verde |
| `NIVEL` | si el cambio toca una ruta crítica, y con qué orden se ve entero |

En Windows, desde PowerShell: `& "C:\Program Files\Git\bin\bash.exe" .claude/verificar.sh`.

## Instalarla

Necesitas [Claude Code](https://code.claude.com/) 2.1.295 o posterior, git y Python 3.11 o posterior (vale el
de `uv python install`). En Windows, [Git for Windows](https://git-scm.com/download/win).

- **Proyecto nuevo**: copia esta carpeta sin `.git`, ejecuta `git init -b main`, abre Claude Code y
  escribe `/arranque`.
- **Proyecto que ya existe**: no copies la plantilla encima. Clónala en otra carpeta y, en
  una rama del proyecto, copia solo `.claude/skills/migrar/`. Después, escribe
  `/migrar <ruta de la plantilla>`: compara lo que tienes con lo nuevo, te enseña qué se
  queda, y trae lo demás cuando dices que sí.

La primera vez, Claude Code te pide confiar en la carpeta: hasta entonces no aplica los
permisos de la plantilla.

## Qué se ejecuta solo

| Pieza | Cuándo | Qué hace |
|---|---|---|
| `sesion.py` | al abrir, retomar, tras `/clear` y tras compactar | si hay un cambio a medias en `PLAN.md`, se lo recuerda a Claude; si no, no dice nada |
| `guard_shell.py` | antes de cada comando | bloquea leer secretos, reescribir la historia de git, descartar cambios sin commit y matar procesos por nombre; pregunta antes de vaciar una base de datos. Si falla, bloquea |
| `verificar.sh --hook` | cuando Claude para | si has cambiado código y está en rojo, se lo devuelve una vez; si sigue en rojo, te avisa. También te dice, una vez, si el cambio toca código crítico o lo que se comprueba (el linter, los tests, la propia plantilla). Con agentes en paralelo, mira la copia de cada uno |

Esto evita descuidos, no es una barrera: un script puede hacer lo que un comando no. Lo que
protege de verdad es que Claude no tenga credenciales de producción.

Si un bloqueo sobra, ejecuta tú el comando. Para probar el verificador y los hooks tras tocarlos:
`bash .claude/hooks/py.sh -m unittest discover -s .claude/scripts`.

## La versión anterior

La v2, con implementer, reviewer, security_reviewer y carpetas por iteración, está en el
commit `707f11c`.
