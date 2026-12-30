---
name: arranque
description: Pone en marcha un proyecto nuevo - que hace, con que ambicion, con que se construye y como se comprueba - y deja escrito lo minimo para empezar a construir.
disable-model-invocation: true
---

# Arranque

Primero qué se construye y para quién; después, con qué. **No preguntes por tecnología
antes de saber qué hace la aplicación.** Pregunta con el método de `entrevista`, y escribe
cada cosa al decidirla, para poder seguir en otra sesión.

Si ya hay código, lo que hay es la decisión tomada: se lee y se confirma. Si además trae
specs u otros documentos de proceso, usa `/migrar`.

## 1. Qué y para quién

Qué problema resuelve, qué puede hacer el usuario (acciones, no adjetivos), qué queda
fuera de la primera versión, qué datos maneja y en qué dispositivos. Para cuánta gente,
qué pasa si falla o pierde datos, presupuesto y plazos.

Con eso, propón la ambición: **personal** (se acepta que sea tosco), **compartido** (los
datos de otros importan) o **producción** (escala, seguridad y operación cuentan desde el
principio). Todo lo demás es proporcional a esto.

Si hay un prototipo, pregunta **qué hace hoy que no se nota cuando falla**. Cada
respuesta será un requisito `[silencioso]`.

→ Dos líneas en `CLAUDE.md` y la lista ordenada de cambios en "Siguiente" de `PLAN.md`,
empezando por lo más pequeño que ya sea útil.

## 2. Con qué

Preferencias y vetos del humano primero. Si no los tiene, 2 o 3 opciones con tu
recomendación. En **compartido** o **producción**, recorre [catalogo.md](catalogo.md): lo
caro de cambiar después se decide ahora, y lo barato se aplaza con su disparador.

Nombra los **supuestos de riesgo**: lo que, si es falso, obliga a cambiar de tecnología.

→ `docs/decisiones.md`, solo lo que el código no va a contar por sí mismo.

## 3. Cómo se comprueba

- Los comandos de `verificar.toml`: tests, lint y tipos en `siempre`; lo lento, en
  `cierre`. Corren a la vez, salvo los que lleven `solo = true`.
- Los tests, sin puertos ni bases de datos fijos (puerto 0, base temporal): es lo que
  permite después `/en-paralelo`.
- El linter, los tipos y los tests no miran `.claude/`: exclúyela **solo en la raíz**
  (`.claude`, no `**/.claude/**`), o en las copias de `/en-paralelo` no comprobarían nada.
- Las **rutas críticas**: dónde un fallo cuesta dinero, datos o seguridad. Pocas. En un
  proyecto personal, a menudo ninguna. Solo si las hay, valora los mutantes (ver
  `.claude/skills/construir/mutantes.md`).
- Los riesgos propios en `docs/seguridad.md`, borrando los apartados que no apliquen. Sin
  red ni datos de otros, borra el fichero.
- Si hay pantallas, `/direccion-visual` antes de la primera.

## 4. El andamiaje

Con el sí del humano, es el primer cambio y se hace aquí mismo:

1. El proyecto con el generador oficial y un "hola mundo" de punta a punta.
2. Los supuestos de riesgo, comprobados.
3. `bash .claude/verificar.sh --cierre` en verde. Después, **planta un fallo en cada
   paso y comprueba que sale en rojo**. *Hubo un comprobador de tipos que no comprobaba
   nada.*
4. El `CLAUDE.md` del proyecto, con la forma del que trae la plantilla. Menos de 60
   líneas. Para cada una: *¿sin ella, Claude se equivocaría?* Si no, fuera.
5. Si el código va a GitHub, copia [ci.yml](ci.yml) a `.github/workflows/verificar.yml` y
   rellena cómo se instala. El hook solo pasa lo rápido y solo cuando trabaja Claude: esto
   pasa el cierre siempre.
6. `git status`, por si hay algo personal, y propón el primer commit.
