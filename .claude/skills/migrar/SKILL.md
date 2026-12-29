---
name: migrar
description: Pasa un proyecto que ya existe (specs por feature, fichero de trampas, carpetas de progreso, un harness anterior) a esta forma de trabajo, por partes y sin perder nada.
argument-hint: "[ruta de la plantilla clonada]"
disable-model-invocation: true
---

# Migrar un proyecto

El cambio de reglas se hace **de una vez**; las specs, **de una en una**, cuando toque.
Un commit por paso, en una rama. No cambies código de producto: solo tests, y solo donde
se indica.

Plantilla clonada, **fuera** del proyecto: `$ARGUMENTS` (si está vacío, pide la ruta). En
el proyecto, de momento, solo hace falta esta skill: lo demás se trae en el paso 1.

## 0. Inventario, sin tocar nada

Si hay una feature a medias, dilo lo primero: conviene cerrarla con las reglas viejas
antes de empezar.

**Lo que el proyecto ha adaptado.** Si su harness viene de una versión anterior de esta
plantilla, compara cada pieza con su original: `git -C <plantilla> show 707f11c:<ruta>` es
la v2. Lo que está igual se sustituye sin más. Lo que ha cambiado, o solo existe aquí, va
en una tabla: qué cambia, qué problema resolvía, cómo lo resuelve la plantilla nueva y qué
propones.

- **Ya cubierto**: la nueva hace lo mismo. Se usa la nueva.
- **Se lleva**: la nueva no lo tiene. Se añade donde toque.
- **Se queda la suya**: lo resuelven distinto y la del proyecto funciona. Aquí gana la del
  proyecto salvo motivo concreto: está probada en su código, y la plantilla no.

Si no está claro qué problema resolvía, pregúntalo. Las normas de la empresa se quedan
siempre.

Enseña también al humano:

- los documentos de specs, trampas, progreso y normas, con su tamaño;
- las **capacidades** que ves (lo que el software sabe hacer) y qué specs y trampas caen
  en cada una;
- los hechos escritos en varios sitios que se contradicen;
- por cuál empezarías: la que más se toca o más falla.

Espera su sí a la lista de piezas y a la de capacidades. Todo lo demás cuelga de ellas.

## 1. El cambio de reglas (un commit)

Dos formas de trabajo cargadas a la vez se contradicen, y Claude elige una al azar. Por
eso esto no se hace a medias:

1. Trae de la plantilla las piezas acordadas y retira las que sustituyen. Fusiona
   `CLAUDE.md`, `.gitignore` y `.claude/settings.json`, sin pisarlos. Al final, ninguna
   regla cargada debe citar algo que ya no existe.
2. Mueve las specs viejas, con `git mv`, a `docs/specs-anteriores/`, y el fichero de
   trampas al lado. Así `specs/` contiene solo lo que ya es verdad comprobada.
3. Añade a `CLAUDE.md`: "Lo que aún no está en `specs/` se describe en
   `docs/specs-anteriores/`: puede estar viejo, manda el código. Al cambiar algo de ahí,
   migra antes su capacidad."
4. Rellena `verificar.toml` con los comandos que ya usa el proyecto y las rutas críticas.
   Planta un fallo en cada paso y comprueba que sale en rojo. Si los tests tardan más de
   un minuto, en `siempre` va solo la parte rápida.
5. Lo pendiente pasa a `PLAN.md`. Las decisiones que el código no cuenta, a
   `docs/decisiones.md`. Las lecciones y normas, a la escalera de `.claude/rules/flujo.md`.

Desde aquí ya se trabaja con lo nuevo.

## 2. Una capacidad (un commit cada una)

Hazlo cuando vayas a tocarla, no todas seguidas. Las que nadie toca pueden esperar.

1. Junta lo que dicen sus specs viejas. Con enmiendas o desviaciones, vale la última.
2. **Compáralo con lo que hace el código.** Donde no coincidan, no elijas tú: enseña una
   lista "la spec dice / el código hace" y que decida el humano. Suele ser lo más valioso
   de la migración.
3. Escribe `specs/<capacidad>.md` en el formato de `specs/_ejemplo.md`, con números
   nuevos. Fuera los detalles de implementación, las tareas y el historial.
4. Reparte sus **trampas** con la tabla de `/trampa`. La mayoría acaban en
   `[silencioso]`. Las que ya no aplican se borran, y se dice cuáles.
5. Cita cada requisito en el test que lo cubre, sin reescribir el test. Si no lo hay,
   escríbelo. Si el test nuevo sale en rojo, has encontrado un fallo real: enséñaselo al
   humano antes de arreglarlo.
6. `bash .claude/verificar.sh --cierre` en verde.
7. Borra de `docs/specs-anteriores/` lo que ya está pasado, con el sí del humano. Sigue en
   git. Si una spec vieja cubre varias capacidades, se borra con la última.

## 3. El final

Cuando `docs/specs-anteriores/` se queda vacía, quita la línea de `CLAUDE.md`. Las
carpetas de progreso se pueden borrar en cualquier momento, con su sí.
