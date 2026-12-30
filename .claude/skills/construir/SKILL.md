---
name: construir
description: Construye el cambio aprobado que hay en "Ahora" de PLAN.md, lo verifica, lo revisa una vez y lo deja listo para commit. Usar tras /spec, o para retomar un cambio a medias.
---

# Construir

Lo haces tú, en esta sesión, no un subagente: arrancar uno en frío obliga a releerlo
todo y a adivinar lo que aquí ya se sabe. Usa `Explore` si tienes que buscar mucho.

## 1. Situarte

Lee "Ahora" en `PLAN.md`, las specs que cita y `git status`. Si está a medias, sigue
por la primera tarea sin marcar. Si no hay nada aprobado, usa `/spec`.

## 2. Construir

Está hecho cuando cada requisito del plan tiene un test que lo comprueba y todo está en
verde, con el cambio más corto que lo consigue. El camino lo eliges tú, con dos
condiciones:

- **Los tests van antes que el código**, y los ves fallar. Basta con que fallen porque eso
  aún no existe: no montes código a medias para que fallen de otra forma. Cada uno cita su
  requisito en el nombre o en un comentario (`test_racha_3_…`, `// RACHA-3`).
- **Marca las tareas en `PLAN.md`** según las acabas, para poder retomarlo si se corta.

El valor esperado sale de la spec, no de la constante del código. Un doble de prueba
respeta los límites del servicio real (paginación, filtros, errores).

Si descubres que la spec está mal o le falta algo, **para y pregunta**: se corrige la
spec y se sigue. No la interpretes en silencio.

## 3. Cerrar en verde

`bash .claude/verificar.sh --cierre`. Avisa de los requisitos sin test y de si el
cambio es crítico, aunque el plan dijera otra cosa.

Lo que sale con `MIRA` no bloquea, pero se mira una vez: un test saltado que cita un
requisito tuyo no lo comprueba; si has cambiado lo que se comprueba, díselo al humano con
el motivo; y los **mutantes supervivientes**, con [mutantes.md](mutantes.md), sin perseguir
el cero.

**Después, úsalo una vez como lo haría el usuario**: arranca el programa de verdad, con datos
de prueba, y haz lo que promete el cambio. Los tests los has escrito tú con la misma idea que
el código: si la idea está mal, los dos están mal y en verde. Con pantallas, en la ventana o
el navegador en que se usa y a su tamaño, y guarda las capturas. Lo que falle así es un test
que falta.

## 4. Una revisión (normal y crítico)

Lanza `revisor` con este encargo y nada más:

```
Cambio: <título>. Nivel: <normal|crítico>. Requisitos: <X-1, X-2>.
Specs: <ficheros>. A propósito: <lo que podría parecer un error y no lo es, o "nada">.
```

- **APROBADO**: sigue. Las notas se las enseñas al humano; no las arregles por tu cuenta.
- **CAMBIOS**: reproduce cada bloqueo antes de tocar nada. Si no se reproduce, dilo y
  no lo arregles. Arregla los demás, cada uno con su test, vuelve a cerrar en verde y
  escribe **al mismo revisor** con `SendMessage`, que ya tiene el contexto.
- **Sin veredicto** (se cortó o falló): no cuenta como aprobado. Pídele al mismo revisor
  que termine; si vuelve a pasar, dile al humano que el cambio no está revisado.
- **Si la segunda pasada no aprueba, para** y enséñaselo al humano. Dos rondas sin
  acuerdo suelen ser una spec ambigua, y otra vuelta no la arregla.

## 5. Terminar

1. Con pantallas, enséñale las capturas al humano y espera su visto bueno. Con servicios
   reales, dale los pasos en orden, con el resultado esperado y sin pedir secretos.
2. Resume en pocas líneas qué cambia para el usuario, qué lo demuestra (el comando, y qué
   viste al usarlo) y qué **no** se ha comprobado. Propón el commit, en la rama en la que
   estás, con este mensaje:

   ```
   <qué cambia para el usuario>

   Requisitos: <X-1, X-2>
   Revision: <1 si se aprobó a la primera, 2 si a la segunda, 0 si no hubo>
   ```
3. Con el sí, y no antes, vacía "Ahora" en `PLAN.md`: hasta entonces es lo que recuerda que
   hay trabajo sin commitear. Lo que quede suelto va a "Siguiente", en una línea. Spec, tests,
   código y plan van en el mismo commit.
4. Propón `/clear`.
