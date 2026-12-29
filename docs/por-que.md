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
  dentro de la spec de su capacidad, y esa marca **obliga a tener un test**: el cierre sale
  en rojo si falta. `/trampa` la convierte; `/migrar` reparte un fichero que ya exista.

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
- **Cambio.** Construye la propia sesión, que ya tiene el contexto. Hay **un** agente, el
  revisor, porque ahí empezar de cero sí es una ventaja: no ha visto las excusas. Da una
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

## Qué se conserva de la v2, y por qué

- **Los dos hooks de seguridad**: cada regla viene de un incidente, y ya eran la forma
  correcta (una comprobación, no un párrafo). Solo se ha arreglado el lanzador, que no
  encontraba el Python de `uv` y bloqueaba todos los comandos.
- **La entrevista por rondas con recomendación**, el **catálogo** de arquitectura y la
  **dirección visual**: funcionaban y solo se cargan cuando se usan.
- **La aprobación de la spec y del commit**, que son tuyas.
- **La lista de seguridad**, que ahora solo se lee en los cambios críticos.

## En números

| Instrucciones que se leen (palabras) | v2 | v3 |
|---|---|---|
| Siempre | 554 | 529 |
| Sesión principal, al construir | 4.209 | 471 |
| Agente que implementa | 991 | — |
| Revisión (funcional y de seguridad) | 1.422 | 424 |

En el proyecto de prueba, repetir la verificación completa sin cambios pasó de 7,4 s a
0,8 s. Es un proyecto diminuto: en uno real, la diferencia es lo que tarden tus tests.

## Lo que no está demostrado

- **No se ha medido la v3 contra la v2 en una feature real.** Lo de arriba es tamaño de
  instrucciones y comandos evitados, no calidad ni coste total.
- **Lo probado es pequeño.** Con sesiones reales, en proyectos de juguete de un par de
  ficheros: un cambio crítico con `/construir`, tres veces (entre 71 y 103 s, y entre 0,44 y
  0,63 $, siempre aprobado a la primera revisión), y `/migrar` desde la v2 (inventario,
  cambio de reglas y una capacidad: 137 s, 1,73 $). Encontró las tres contradicciones entre
  spec y código que se habían puesto a propósito y, en otro proyecto, las adaptaciones
  propias que había que conservar. Un proyecto grande costará más y dará sorpresas.
- **No se ha probado** una revisión que rechace, ni `/arranque`, `/spec` y `/trampa` con una
  persona contestando.
- **Los estudios tienen límites.** Uno encontró que los ficheros de contexto encarecen más
  de un 20 % sin resolver más tareas [8], y otro, que ahorran tiempo, aunque no midió si las
  tareas quedaban bien [9]. Coinciden en lo práctico: pocas líneas y nada que ya se vea en
  el código.
- Que un test cite un requisito no prueba que lo compruebe. Por eso se escribe viéndolo
  fallar, y por eso existen el revisor y, en lo crítico, los mutantes.

## Cómo seguir mejorándola sin que vuelva a crecer

1. **Quita antes de añadir.** Cada pieza supone algo que el modelo no sabe hacer solo, y eso
   caduca. Con cada modelo nuevo, quita una, trabaja una semana y mira si la echas de
   menos. De una en una: si quitas varias, no sabrás cuál importaba [4].
2. **Un error repetido sube por la escalera**: test o tipo, lint, hook y, solo al final, una
   línea en `CLAUDE.md`.
3. **Dos señales de que va mal**: el revisor pide una segunda pasada en más de uno de cada
   tres cambios (specs ambiguas), o `CLAUDE.md` y `flujo.md` juntos pasan de 150 líneas.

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

También: [Harness engineering](https://openai.com/index/harness-engineering/) (OpenAI, 2026), de
donde sale usar `CLAUDE.md` como mapa corto y pasar las normas al linter: probaron un único
fichero enorme y no funcionó. Y [mattpocock/skills](https://github.com/mattpocock/skills),
base de la entrevista.
