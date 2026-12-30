---
name: spec
description: Acuerda con el humano que va a cambiar en el comportamiento del software antes de escribir codigo, y lo deja en specs/ y PLAN.md. Usar cuando pida una funcionalidad nueva o cambiar lo que hace algo que ya existe. No para fallos claros, textos ni refactors.
---

# Spec

Sale de aquí: el cambio en `specs/`, el plan en `PLAN.md` y el sí del humano. Nada de
código.

## 1. Entender

Lee `PLAN.md`, la spec de la capacidad afectada (si existe) y el código que toca. Si
ya hay un cambio en curso en "Ahora", pregunta antes de empezar otro.

Después pregunta lo ambiguo con el método de `entrevista`. Solo lo que **cambie el
comportamiento** y no puedas averiguar tú. Si todo está claro, no preguntes por
preguntar. Repasa siempre estos cuatro, que es donde se escapan las cosas:

- los límites: vacío, máximo, repetido, a la vez, servicio caído;
- **qué fallaría sin que nadie se enterara**;
- qué queda fuera;
- cómo se comprueba que funciona.

## 2. Escribir el cambio en `specs/`

Hay un fichero por **capacidad** (lo que el software sabe hacer: `rachas.md`,
`pagos.md`), no por tarea ni por fecha. Edita el que toca. El formato está en
`specs/_ejemplo.md`.

- La spec dice **qué hace el software cuando este cambio esté terminado**. Se corrige
  o se borra lo que deja de ser verdad; la versión anterior está en git. No hay
  enmiendas ni versiones. Lo que se hará más adelante va a `PLAN.md`.
- Cada requisito es comportamiento observable, con valores concretos, en una o dos
  líneas. **No digas cómo se implementa**: un detalle equivocado aquí se arrastra a
  todo lo de abajo.
- Los números no se reutilizan ni se renumeran: los tests los citan.
- `[silencioso]` si al romperse nadie se enteraría. No puede ser `[manual]`.
- `[manual: por qué]` si de verdad no se puede probar con un test.
- Más de unas 150 líneas son dos capacidades.

## 3. Escribir "Ahora" en `PLAN.md`

Título, nivel, requisitos que cambian y entre 2 y 7 tareas, cada una comprobable por
separado. Si salen más, propón partir el cambio en dos.

Si has decidido algo que el código no va a contar (una librería, un formato, una
renuncia), apúntalo en `docs/decisiones.md`.

## 4. El sí

Enseña el cambio en corto: los requisitos nuevos, los que cambian (antes → después) y
los que se quitan, más lo que queda fuera. Pide aprobación con `AskUserQuestion`. Con
el sí, escribe `aprobado AAAA-MM-DD` junto al título en `PLAN.md`.

Si la conversación ha sido larga, propón `/clear` y luego `/construir`: todo lo que
hace falta ya está escrito, y se construye mejor sin las idas y vueltas delante. Si ha
sido corta, sigue directamente.
