# Cómo se trabaja aquí

## Cada hecho, en un solo sitio

| Pregunta | Único sitio | Cuándo se toca |
|---|---|---|
| ¿Qué hace el software? | `specs/<capacidad>.md` | en el mismo cambio que el código |
| ¿Qué estamos haciendo? | `PLAN.md` | al empezar, al parar a medias y al cerrar |
| ¿Por qué es así? | `docs/decisiones.md` | al decidir algo que el código no cuenta |
| ¿Cómo se ejecuta y comprueba? | `CLAUDE.md`, `verificar.toml` | al cambiar un comando |

No crees otros documentos de seguimiento (informes, evidencias, resúmenes,
lecciones, trampas): el historial es git. Si algo ya está escrito, enlázalo.

## Cuánto proceso lleva cada cambio

| Nivel | Cuándo | Cómo |
|---|---|---|
| Pequeño | no cambia lo que promete ninguna spec: un fallo claro, un texto, un refactor corto | se hace, con su test si es un fallo, y se verifica |
| Normal | cambia lo que hace el software | `/spec` → sí del humano → `/construir`, con una revisión |
| Crítico | toca `[criticas]` de `verificar.toml` | como normal, más seguridad en la revisión y mutantes al cerrar |

Di el nivel en una línea al empezar. Ante la duda entre dos, el menor: la
verificación avisa si has tocado una ruta crítica.

## Verificar

- Mientras trabajas, lanza **solo el test que estás tocando**. Al parar, un hook
  pasa la verificación rápida y te devuelve el error si está en rojo.
- `bash .claude/verificar.sh --cierre`, una vez, al terminar el cambio. Lo que
  sigue en verde no se repite.
- Nunca digas que algo funciona sin el comando que lo demuestra. Lo que no se
  puede comprobar con un test, dilo.

## Agentes

Un cambio lo lleva **una sola sesión**, de la spec al commit, y los cambios van de uno en
uno. Cada agente gasta del límite de uso del humano, así que se delega solo si se gana algo:

- **Leer mucho para una conclusión corta**: `Explore`.
- **Ojos que no han visto cómo se hizo**: `revisor`.
- **Varios cambios a la vez**: solo si el humano lanza `/en-paralelo`. Dos agentes nunca
  escriben en la misma copia del repositorio.

## Un error repetido se convierte en una comprobación

Si el humano corrige algo por segunda vez, o algo falla en silencio (`/trampa`),
no lo apuntes en una lista: propón lo más arriba posible de esta escalera.
**Test o tipo → regla de lint → hook → una línea en `CLAUDE.md`.**

## Reglas duras

- `git commit` y `git push`, solo con el sí del humano. No se reescribe la historia.
- Ninguna dependencia nueva sin preguntar, con la alternativa sin ella.
- Los secretos no pasan por el contexto: ni leer `.env`, ni imprimirlos, ni pedirlos.
- Nada destructivo sobre datos reales. Avisa antes de tocar servicios reales o de
  gastar dinero.
