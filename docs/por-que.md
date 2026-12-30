# Por qué esta forma de trabajar

Es de la plantilla, no del proyecto: explica qué se cambió respecto a la v2, por qué y con
qué evidencia. Claude no lo carga. Puedes borrarlo al copiar la plantilla.

## La idea en una frase

**Cada hecho vive en un solo sitio y, si se puede, lo vigila una máquina y no un párrafo.**

La v2 respondía a cada incidente con una regla escrita. Las reglas eran buenas, pero hay
que leerlas en cada vuelta, se repiten en varios ficheros y dependen de que el agente se
acuerde. La v3 convierte en comprobación lo que puede y quita lo demás.

## Qué dolía, de dónde venía y qué se ha hecho

### 1. "Tengo información suelta por demasiados sitios y se actualizan demasiadas cosas"

- **Causa.** La v2 guardaba el estado de una feature en la spec (tareas, enmiendas,
  desviaciones), en `docs/proyecto.md` (features, estado, pendiente, lecciones) y en tres o
  cuatro ficheros por vuelta (`impl`, `evidence`, `review`, `security`). La regla de los
  mutantes aparecía en 7 documentos.
- **Cambio.** Cuatro preguntas, cuatro sitios: qué hace (`specs/`), qué estamos haciendo
  (`PLAN.md`), por qué (`docs/decisiones.md`) y cómo se ejecuta (`CLAUDE.md` y
  `verificar.toml`). Un cambio normal toca dos: su spec y el plan. Los informes de los
  agentes son mensajes, no ficheros.
- **Qué se pierde.** El recuento de vueltas por feature. Servía para mejorar la plantilla,
  no para construir el producto.

### 2. "Las trampas son cosas de las specs que fallan en silencio"

- **Causa.** Una trampa es un requisito que nadie escribió como tal. En una lista aparte,
  solo protege si alguien la lee en el momento justo.
- **Cambio.** No hay fichero de trampas. Cada una es un requisito marcado `[silencioso]`
  dentro de la spec de su capacidad. Como cualquier requisito, sale en rojo si no tiene test;
  la marca avisa al revisor y **no deja despacharlo con un "se mira a mano"**. `/trampa` la convierte; `/migrar` reparte un fichero que ya exista.

### 3. "Las specs se quedan viejas"

- **Causa.** Había una spec por feature. A la quinta, para saber qué hace el software hay
  que leer cinco y restar enmiendas.
- **Cambio.** Una spec por **capacidad**, que siempre dice lo que hay hoy. Se edita, no se
  enmienda: la historia es `git log specs/pagos.md`, y lo que apruebas es ese diff. Los
  tests citan el número de cada requisito, y el verificador compara las dos listas.
- **De dónde sale.** Es la spec "anclada", que un estudio de 2026 recomienda para software
  que dura [1], y el modelo de specs vivas de OpenSpec [2], sin su carpeta por cambio.

### 4. "Tarda demasiado y relanza comandos, como los mutantes"

- **Causa.** Por diseño, el implementer y el reviewer lanzaban la misma verificación y los
  mismos mutantes, en cada vuelta. Con 11 revisiones en una feature, hasta 22 pasadas.
- **Cambio.** `verificar.sh` recuerda qué está en verde y no lo repite hasta que cambia el
  código. El revisor puede pedirlo todo otra vez: responde al instante. Los mutantes corren
  una vez por versión del código crítico y solo sobre lo que ha cambiado.
- **Los mutantes ya no bloquean.** Dos de cada tres de los 93 rechazos eran por tests o
  mutantes. Google, que los usa con miles de programadores, muta solo las líneas
  cambiadas, limita cuántos enseña y **no bloquea** por ellos salvo que un revisor humano
  lo pida [3].

### 5. "Los agentes se relanzaban y gastaban un montón de tokens"

- **Causa.** Cada vuelta arrancaba en frío un implementer, un reviewer y a veces un
  security_reviewer, y cada uno releía entre 5 y 8 documentos.
- **Cambio.** Construye la propia sesión, que ya tiene el contexto. De serie hay **un**
  agente, el revisor, porque ahí empezar de cero sí es una ventaja: no ha visto las excusas. Da una
  pasada y, si pide cambios, el mismo agente comprueba solo eso. A la segunda sin acuerdo,
  decide el humano.
- **De dónde sale.** Anthropic midió 9 $ y 20 minutos con un agente solo, frente a 200 $ y
  6 horas con el montaje completo. El resultado era mejor, pero concluyen que un evaluador
  aparte compensa solo cuando la tarea supera lo que el modelo hace bien solo. Con un
  modelo mejor, quitaron los tramos y lo dejaron en una pasada al final [4]. Cognition
  defiende lo mismo: un hilo único por defecto [5].
- **¿No es el revisor otro papel fijo?** El equipo de Claude aconseja evitar los agentes que
  imitan un organigrama y la delegación obligatoria: en su prueba, obligar a delegar costó
  un 55 % más [10]. En otra, con planificador, implementador, tester y revisor, se
  gastaban más tokens en coordinarse que en trabajar [11]. Eso era la v2. El revisor no
  está separado por su cargo, sino porque **no ha visto cómo se hizo el código**, que es el
  uso que sí recomiendan. Si algún día deja de encontrar cosas, quítalo.
- **El revisor tiene una lista cerrada de lo que bloquea** y debe decir cómo se reproduce.
  A quien le pides que encuentre problemas, siempre encuentra alguno [6].

### 6. Todo llevaba el mismo proceso

- **Cambio.** Tres niveles: pequeño, normal y crítico. Una crítica habitual a las
  herramientas de specs es que usan el mismo mazo para todo: en una prueba, un fallo
  pequeño acabó en 16 criterios de aceptación [7]. El nivel crítico no se opina: lo dicen
  las rutas de `verificar.toml`.

### 7. Instrucciones que un modelo actual ya no necesita

- **`/construir` dice cuándo está hecho, no cada paso.** Los pasos fijos están entre lo que
  aconsejan quitar [10]. Con el guion anterior, Claude llegó a añadir un parámetro sin usar
  solo para que un test fallara "por el motivo correcto". Al soltarlo, el mismo cambio pasó
  de 103 s a 71 y 80 s (una pasada antes y dos después: un indicio, no una prueba).
- **El revisor, en esfuerzo medio**, que es de donde aconsejan partir con Opus 5.6 [12]. Si
  se le escapan cosas, súbelo antes de escribirle más instrucciones.
- **Un "nunca" tiene que ser un bloqueo**, no una frase. "Nada destructivo sobre datos
  reales" era la única regla dura sin comprobación: ahora el hook **pregunta** antes de un
  `DROP`, un `TRUNCATE`, un `DELETE` sin `WHERE` o un `migrate reset`. No bloquea, porque no
  sabe si la base es la de pruebas, y no ve lo que hay dentro de un script. Lo que protege de
  verdad es que Claude no tenga credenciales de producción.

## La v3.1: qué se ha cambiado y por qué

Sale de revisar la v3 contra lo que publican Anthropic, OpenAI y otros, y de probarla con
sesiones reales. Lo primero fue buscar dónde **daba por bueno algo que no lo era**, que en un
harness es el peor fallo: se deja de mirar.

### Verdes que no lo eran

| Qué pasaba (reproducido) | Qué se ha hecho |
|---|---|
| Borrar o mover un fichero crítico decía "no toca rutas críticas" | cuenta todo lo tocado, también lo borrado |
| Un commit a medias en una rama escondía lo crítico que llevaba | se compara con el último commit revisado, o con donde se separó la rama; si no sabe cuál es la principal, lo dice |
| Un requisito como `SESIÓN-1`, `PAGO-WEB-1` o `**RACHA-1:**` se ignoraba | sale en rojo: mal escrito. También una spec sin ningún requisito |
| Una variable `usuario_1` en un test daba por probado `USUARIO-1` | el guion bajo solo vale en el nombre de un test |
| Una ruta crítica que ya no existe no vigilaba nada | `MIRA` |
| Cambiar un `.md` que el programa usa como dato decía `IGUAL` | solo no cuentan los documentos de la plantilla |
| Un test saltado que cita su requisito lo daba por comprobado | `MIRA`, con su sitio |
| Una errata en `verificar.toml` (`[critica]`, una lista sin corchetes) apagaba la vigilancia | es un error |
| En las copias de `/en-paralelo`, un linter que excluye `**/.claude/**` no miraba nada | se avisa al arrancar y antes de repartir |
| Al revisor no le salían los ficheros nuevos en `git diff` | se le dice que los lea enteros |
| Si el revisor se cortaba, nada decía que eso no es un aprobado | es "sin veredicto" |

### Las guardas miraban el texto, no la orden

- **Causa.** `git log --grep rebase` se bloqueaba, y `git push origin +main`, que sí
  reescribe la historia, pasaba. También `git commit -anm`, `git checkout <fichero>` y
  `grep -r CLAVE .`, que enseña el `.env` sin nombrarlo. Y `taskkill //IM`, que en Git Bash es
  la única forma que funciona: la regla nacida de aquel incidente no lo habría parado.
- **Cambio.** Se mira qué suborden de git es y qué hace. Y si la guarda se rompe, bloquea
  (`onFailure`): antes, un fallo suyo dejaba pasar el comando.
- **Qué se pierde.** `git switch -f`, `git worktree remove --force` y parecidos ahora los
  ejecutas tú.

### Relajar una comprobación se mira al acabar, no al editar

- **Causa.** `guard_config.py` preguntaba antes de tocar la configuración del linter o de los
  tests, pero solo veía las herramientas de editar. En cuatro sesiones de prueba, Claude
  escribió ficheros por la terminal al menos nueve veces.
- **Cambio.** Se ha quitado. Al parar y al cerrar se mira **el resultado**, se haya tocado como
  se haya tocado, y te lo dice una vez. El fichero que guarda qué está en verde lo protege un
  permiso.
- **Qué se pierde.** Antes preguntaba, y ahora avisa cuando ya está hecho. Sigue sin commit, así
  que se deshace igual.

### El hilo, si la sesión se corta

- **Causa.** Dependía de que el resumen de la conversación se acordara de `PLAN.md`.
- **Cambio.** Un hook lo pone delante al abrir y tras compactar. Sin nada a medias, no
  escribe ni gasta nada. Sustituye al apartado "Al compactar" de `flujo.md`: una máquina en
  vez de un párrafo.

### Varios cambios a la vez, si se quiere

- **Causa.** No había forma segura: dos agentes en la misma carpeta se pisan, y el hook
  comprobaba la carpeta principal aunque el trabajo estuviera en otra copia.
- **Cambio.** `/en-paralelo`, con una copia por cambio (worktree), un solo acuerdo al
  principio, y la verificación completa cada vez que se junta uno. La spec, los tests y el
  código de cada cambio van en el mismo commit.
- **Por qué es opcional.** Anthropic dice que varios agentes suelen gastar entre 3 y 10
  veces más, y que compensan en tres casos: proteger el contexto, tareas de verdad
  independientes y herramientas especializadas [11]. Lo primero ya lo hacen `Explore` y el
  revisor; lo segundo depende de lo que tengas pendiente y del límite de uso que te quede,
  y eso solo lo sabes tú.
- **El `constructor` edita sin preguntar** (`acceptEdits`), porque está en su copia y nada
  llega a tu rama sin tu sí. Si no te convence, quita esa línea de su fichero.
- **Descartado.** Los equipos de agentes: son experimentales y comparten carpeta [13].

### Usar el programa, no solo sus tests

- **Causa.** El código y los tests los escribe el mismo modelo con la misma idea en la cabeza.
  Si la entendió mal, los dos están mal y en verde. La máquina tampoco lo ve: comprueba que
  hay un test que cita el requisito, no que compruebe lo que dice.
- **Cambio.** `/construir` arranca el programa y usa el cambio una vez antes de la revisión,
  y te cuenta qué vio.
- **Qué se pierde.** Un rato por cambio.

### Lo que dijo un revisor sin contexto

Al terminar, otro agente revisó la v3.1 sin saber cómo se había hecho. Dijo que la idea vale y
que no estaba para usarse: reprodujo seis verdes falsos y varias falsas alarmas que se habían
escapado. Están corregidos, cada uno con su test, y en las tablas de arriba. También opinó:

- **En un proyecto personal pequeño, esto aporta poco** frente a un `CLAUDE.md` corto, buenos
  tests, un hook que los pase y una revisión con contexto limpio. Se nota en lo que dura meses
  o guarda datos de otros.
- **El mayor riesgo es que el harness sea el proyecto.** Aconseja usarlo un mes sin tocarlo.
- **Quitaría tres piezas.** `guard_config.py`: hecho. Media `guard_shell.py`: se queda, con las
  falsas alarmas corregidas, y es la primera candidata si vuelve a molestar. Los mutantes: se
  quedan, porque no corren si no se configuran.

### Menor

- `solo = true`, para pasos que comparten puerto o base de datos.
- `Revision: 1` o `2` en el commit: así la señal de abajo se mide sin otro documento.
- Un flujo de GitHub, si el proyecto está ahí: el hook solo pasa lo rápido, y solo cuando
  trabaja Claude.
- `/auditar` sale del revisor a su propia skill, y parte el repositorio si es grande.

## Qué se conserva de la v2, y por qué

- **El hook de seguridad de la terminal**: cada regla viene de un incidente, y ya era la forma
  correcta (una comprobación, no un párrafo). Solo se ha arreglado el lanzador, que no
  encontraba el Python de `uv` y bloqueaba todos los comandos.
- **La entrevista por rondas con recomendación**, el **catálogo** de arquitectura y la
  **dirección visual**: funcionaban y solo se cargan cuando se usan.
- **La aprobación de la spec y del commit**, que son tuyas.
- **La lista de seguridad**, que ahora solo se lee en los cambios críticos.

## En números

| Instrucciones que se leen (palabras) | v2 | v3 | v3.1 |
|---|---|---|---|
| Siempre | 554 | 522 | 588 |
| Sesión principal, al construir | 4.209 | 503 | 706 |
| Agente que implementa | 991 | — | — |
| Revisión (funcional y de seguridad) | 1.422 | 469 | 487 |
| Solo con `/en-paralelo` | — | — | 747, y 259 cada agente |

Ha crecido: es lo que cuestan usar el programa, saber cuándo delegar y qué hacer sin veredicto.
Lo siguiente debería ser quitar, no añadir.

En el proyecto de prueba, repetir la verificación completa sin cambios pasó de 7,4 s a
0,8 s. Es un proyecto diminuto: en uno real, la diferencia es lo que tarden tus tests.

Los mismos dos cambios pequeños, con las dos formas, en un proyecto de juguete:

| | Trabajando | Coste |
|---|---|---|
| En serie, en la misma sesión | 178 s | 1,08 $ |
| `/en-paralelo` | 98 s | 1,06 $ |

Es **una** prueba de cada: indica que funciona y que ahorra tiempo, no cuánto. Que cueste lo
mismo no es lo esperable en un proyecto grande, donde cada agente tiene más que leer.

## Lo que no está demostrado

- **No se ha medido la v3 contra la v2 en una feature real.** Lo de arriba es tamaño de
  instrucciones y comandos evitados, no calidad ni coste total.
- **Lo probado es pequeño.** Con sesiones reales, en proyectos de juguete de un par de
  ficheros: un cambio crítico con `/construir`, tres veces (entre 71 y 103 s, y entre 0,44 y
  0,63 $, siempre aprobado a la primera revisión), y `/migrar` desde la v2 (inventario,
  cambio de reglas y una capacidad: 137 s, 1,73 $). Encontró las tres contradicciones entre
  spec y código que se habían puesto a propósito y, en otro proyecto, las adaptaciones
  propias que había que conservar. Un proyecto grande costará más y dará sorpresas.
- **De la v3.1 se ha probado con sesiones reales**, una vez cada cosa y en el mismo proyecto
  de juguete: retomar un cambio a medias, los bloqueos de git, dos cambios en paralelo hasta
  el commit, dos que dependen uno del otro (se negó a separarlos), una revisión con un fallo
  plantado en un fichero nuevo (lo encontró, y otro real) y una spec contradictoria (paró a
  preguntar). Los permisos los contestaba un script, no una persona.
- **No se ha probado** juntar cambios que chocan, tres o cuatro a la vez, un agente que se
  para a preguntar, que se acabe el límite a mitad, `/auditar`, el flujo de GitHub, ni
  `/arranque` y `/trampa` con una persona contestando. En serie, los commits de la prueba no
  llevaban la línea `Revision:`; se ha puesto la forma del mensaje, sin volver a probarla.
- **Los estudios tienen límites.** Uno encontró que los ficheros de contexto encarecen más
  de un 20 % sin resolver más tareas [8], y otro, que ahorran tiempo, aunque no midió si las
  tareas quedaban bien [9]. Coinciden en lo práctico: pocas líneas y nada que ya se vea en
  el código.
- **Nada de lo que cambió tras la revisión se ha usado en una sesión real**, solo con tests:
  usar el programa antes de revisar, el aviso de código crítico y vaciar el plan tras el sí.
- Que un test cite un requisito no prueba que lo compruebe. Por eso se escribe viéndolo
  fallar, y por eso existen el revisor y, en lo crítico, los mutantes.

## Cómo seguir mejorándola sin que vuelva a crecer

1. **Quita antes de añadir.** Cada pieza supone algo que el modelo no sabe hacer solo, y eso
   caduca. Con cada modelo nuevo, quita una, trabaja una semana y mira si la echas de
   menos. De una en una: si quitas varias, no sabrás cuál importaba [4].
2. **Un error repetido sube por la escalera**: test o tipo, lint, hook y, solo al final, una
   línea en `CLAUDE.md`.
3. **Dos señales de que va mal**: el revisor pide una segunda pasada en más de uno de cada
   tres cambios (specs ambiguas; compara `git log --grep '^Revision: 2' --oneline` con
   `'^Revision: 1'`), o `CLAUDE.md` y `flujo.md` juntos pasan de 150 líneas.

## Fuentes (consultadas el 2026-12-29)

1. [Spec-Driven Development: From Code to Contract](https://arxiv.org/html/2602.00180v1) (arXiv, 2026)
2. [OpenSpec](https://github.com/Fission-AI/OpenSpec)
3. [Practical Mutation Testing at Scale](https://arxiv.org/abs/2102.11378) (Google, 2021)
4. [Harness design for long-running apps](https://www.anthropic.com/engineering/harness-design-long-running-apps) (Anthropic, 2026)
5. [Don't Build Multi-Agents](https://cognition.ai/blog/dont-build-multi-agents) (Cognition, 2025)
6. [Best practices for Claude Code](https://code.claude.com/docs/en/best-practices) (Anthropic)
7. [Understanding Spec-Driven Development](https://martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html) (B. Böckeler, 2025)
8. [Evaluating AGENTS.md](https://arxiv.org/abs/2602.11988) (ETH Zúrich, 2026)
9. [On the Impact of AGENTS.md Files](https://arxiv.org/abs/2601.20404) (2026)
10. [Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/) (equipo de Claude, 2026)
11. [Building multi-agent systems](https://claude.com/resources/articles/building-multi-agent-systems-when-and-how-to-use-them) (Anthropic, 2026)
12. [Getting the most out of Opus 5.6](https://claude.dev/blog/getting-the-most-out-of-opus-5-6/) (equipo de Claude, 2026)
13. Documentación de Claude Code: [agentes en paralelo](https://code.claude.com/docs/en/agents), [worktrees](https://code.claude.com/docs/en/worktrees) y [hooks](https://code.claude.com/docs/en/hooks)

También: [Harness engineering](https://openai.com/index/harness-engineering/) (OpenAI, 2026), de
donde sale usar `CLAUDE.md` como mapa corto y pasar las normas al linter: probaron un único
fichero enorme y no funcionó. Y [mattpocock/skills](https://github.com/mattpocock/skills),
base de la entrevista.
