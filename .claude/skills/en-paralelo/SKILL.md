---
name: en-paralelo
description: Construye a la vez de 2 a 4 cambios que no se tocan, cada uno con su agente y su copia del repositorio, y los junta de uno en uno.
argument-hint: "[qué cambios; por defecto, los primeros de «Siguiente»]"
disable-model-invocation: true
---

# En paralelo

Cambios: $ARGUMENTS (si está vacío, propón tú de "Siguiente" en `PLAN.md`).

Ahorra tiempo, no gasto: cada agente empieza de cero, y varios a la vez se comen antes el
límite de uso de la sesión. Lo que no se puede paralelizar es al humano, así que se le
pregunta todo junto y al principio.

## 1. ¿Se pueden separar?

Mira qué tocaría cada uno (si no lo sabes, un `Explore` por cambio, a la vez). Van juntos
solo si **no comparten**:

- la spec, ni ningún fichero que haya que editar;
- el esquema de la base de datos, las dependencias ni los tipos o la configuración comunes;
- un puerto o una base de datos fijos al pasar los tests.

Mira también que el linter y los tests no excluyan `**/.claude/**`: las copias viven dentro de
esa carpeta, y ahí no comprobarían nada y saldrían en verde. Vale excluirla solo en la raíz.

Y ninguno necesita lo que hace otro. Ante la duda, en serie: juntar mal cuesta más que
esperar. Di en una línea por cambio qué toca y si va en paralelo. Si solo queda uno, usa
`/spec` y `/construir`. El mismo cambio mecánico en muchos ficheros no es esto: es `/batch`.

**Cuántos a la vez lo decide el humano**, que es quien sabe cuánta sesión le queda.
Pregúntaselo junto con el acuerdo del paso 2: todos, menos, o de uno en uno en esta sesión.

## 2. Un solo acuerdo para todos

Las copias salen del último commit: `git status` tiene que estar limpio. Si no lo está,
dilo y espera. Tampoco llevan lo que git ignora: si los tests necesitan un `.env`, propón
un `.worktreeinclude` con esa línea, y Claude Code lo copia sin que nadie lo lea.

Pregunta lo ambiguo de **todos** en las mismas rondas, como en `/spec`, y enseña los
requisitos de cada uno con su número y su texto exacto. **No edites `specs/` aquí**: lo hace
cada agente en su copia, para que spec, tests y código vayan en el mismo commit.

Con el sí, apunta en "Ahora" de `PLAN.md` un bloque por cambio, con el texto de sus
requisitos: si la sesión se corta, es lo único que queda de lo acordado.

## 3. Lanzarlos

Un `constructor` por cambio, **todos en el mismo mensaje**, cada uno con este encargo:

```
Cambio: <título>. Nivel: <normal|crítico>. Spec: specs/<capacidad>.md
Requisitos aprobados, literales:
- **X-4** — …
Toca: <ficheros o carpetas>. No tocar: <lo de los demás cambios>.
Ya se sabe: <rutas, decisiones y trampas que le ahorren buscar, o "nada">.
```

En cuanto arranquen, apunta en su bloque de "Ahora" la copia de cada uno (`git worktree
list`). Mientras trabajan, no edites código en esta carpeta.

**Si la sesión se corta o se acaba el límite**, no se pierde nada: lo hecho sigue en su
copia, sin commit. Al volver, mira el `git status` y el cierre de cada copia y termina tú lo
que falte, de una en una. No relances agentes para rehacerlo.

## 4. Juntarlos, de uno en uno

Según van acabando:

- **PARADO**: pregunta al humano y contesta **al mismo agente** con `SendMessage`.
- **LISTO**: enseña su resumen. Con el sí del humano al commit:
  1. en su copia, `git -C <copia> add -A` y `git -C <copia> commit`, con el mensaje como en
     `/construir` (incluida la línea `Revision:`);
  2. aquí, `git cherry-pick <rama>`;
  3. `bash .claude/verificar.sh --cierre`. **Dos verdes por separado no son un verde
     juntos**: hasta que no lo está, no se trae el siguiente.

Si choca, resuélvelo si es evidente. Si no, `git cherry-pick --abort` y enséñaselo al
humano: el reparto estaba mal, y ese cambio se rehace sobre lo ya juntado.

## 5. Recoger

Por cada cambio juntado, `git worktree remove <copia>`, sin `--force`. Si dice que está
bloqueada (`locked`), `git worktree unlock <copia>` y otra vez, solo si su agente ya ha
terminado. Si dice que hay cambios, es que queda trabajo dentro. Después, `git branch -D <rama>`.

Vacía "Ahora", quita los cambios de "Siguiente" y propón un último commit con `PLAN.md`: la
próxima vez, `git status` tiene que estar limpio. Resume qué ha entrado, qué lo demuestra y qué no se ha comprobado.
