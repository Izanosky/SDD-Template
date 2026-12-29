---
name: entrevista
description: Metodo de preguntas por rondas, cada una con recomendacion, hasta que no quede ninguna decision tomada en silencio. Lo usan /arranque, /spec y /direccion-visual; tambien sirve sola ("entrevistame sobre X").
---

# Entrevista

Una decisión que nadie tomó la acaba tomando el código por omisión. Esto las saca a la
luz antes. Adaptada de `grill-me`, de Matt Pocock (MIT).

- **Por rondas, como mucho 4 preguntas en cada una.** Tantas rondas como hagan falta.
  *Con todo de golpe, las respuestas acababan siendo "sigue".*
- En cada ronda, solo lo que ya se puede preguntar sin suponer respuestas que aún no
  tienes. Empieza por lo que más condiciona al resto, y recalcula tras cada respuesta.
- **Cada pregunta lleva tu recomendación y su porqué** para este proyecto. Usa
  `AskUserQuestion`, con la recomendada primero.
- Lo obvio se propone en bloque, para aceptarlo de una vez.
- **Los hechos los buscas tú**: lo que dice el repo, una versión, un límite. **Las
  decisiones son del humano.** Si buscar algo cuesta dinero o mucho rato, pregúntalo.
- **"No lo sé" vale**: explica en dos líneas qué está en juego, recomienda y márcalo
  como revisable.

Termina cuando no queda nada abierto. Resume lo acordado y pide confirmación antes de
actuar.
