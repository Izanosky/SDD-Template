# Plantilla: trabajar por specs con Claude Code

Acuerdas **qué** debe hacer el software, Claude lo construye y una máquina comprueba que la
spec, los tests y el código dicen lo mismo.

El porqué de cada decisión, con sus fuentes, está en [docs/por-que.md](docs/por-que.md).

## Cómo es un día normal

```
/spec  ──►  tu sí  ──►  /construir  ──►  verificación  ──►  una revisión  ──►  tu commit
```

1. **"Quiero que se pueda congelar la racha un día"**. Claude te pregunta lo ambiguo, edita
   `specs/rachas.md` y te enseña qué cambia. Dices que sí o corriges.
2. **`/construir`**. Escribe cada test, lo ve fallar y lo pone en verde. Al terminar pasa la
   verificación completa, y un revisor que no ha visto el proceso lo compara con la spec.
3. Te enseña el resultado, qué lo demuestra y qué **no** se ha comprobado. Commit.

Los arreglos pequeños se piden sin más, sin spec ni revisor. De vez en cuando, si hay datos
de otros o dinero: "lanza el revisor en auditoría".

| Escribe | Para |
|---|---|
| `/arranque` | empezar un proyecto nuevo |
| `/migrar` | traer un proyecto que ya existe, con sus specs y sus trampas |
| `/spec` | acordar un cambio en lo que hace el software |
| `/construir` | construirlo, o seguir donde se quedó |
| `/trampa` | algo falla en silencio: que no vuelva a pasar |
| `/direccion-visual` | decidir el aspecto antes de la primera pantalla |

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

| Sale | Significa |
|---|---|
| `OK` / `IGUAL` | en verde ahora / en verde desde antes, sin cambios |
| `FALLA` | en rojo: hay que arreglarlo |
| `MIRA` | mutantes que ningún test ha notado: decide si falta un test |
| `NADA` / `ESPERA` | los mutantes no hacen falta / esperan a que lo demás esté en verde |

En Windows, desde PowerShell: `& "C:\Program Files\Git\bin\bash.exe" .claude/verificar.sh`.

## Instalarla

Necesitas [Claude Code](https://code.claude.com/), git y Python 3.11 o posterior (vale el
de `uv python install`). En Windows, [Git for Windows](https://git-scm.com/download/win).

- **Proyecto nuevo**: copia esta carpeta sin `.git`, ejecuta `git init`, abre Claude Code y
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
| `guard_shell.py` | antes de cada comando | bloquea leer secretos, reescribir la historia de git, descartar cambios sin commit y matar procesos por nombre; pregunta antes de vaciar una base de datos |
| `guard_config.py` | antes de editar | pregunta si se toca la configuración del linter, de los tests o de la propia plantilla |
| `verificar.sh --hook` | cuando Claude para | si has cambiado código y está en rojo, se lo devuelve una vez; si sigue en rojo, te avisa |

Si un bloqueo sobra, ejecuta tú el comando. Para probar el verificador y el hook tras tocarlos:
`python -m unittest discover -s .claude/scripts`.

## La versión anterior

La v2, con implementer, reviewer, security_reviewer y carpetas por iteración, está en el
commit `707f11c`.
