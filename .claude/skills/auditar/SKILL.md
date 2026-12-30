---
name: auditar
description: Revisa la seguridad del repositorio entero con el revisor, de una vez o por trozos. Para cuando hay datos de otros o dinero, y antes de publicar.
argument-hint: "[solo una parte]"
disable-model-invocation: true
---

# Auditar

Busca lo que ninguna revisión de un cambio puede ver: una ruta vieja que no conoce un rol
nuevo, un permiso que se perdió por el camino.

Alcance: $ARGUMENTS (si está vacío, todo el repositorio).

1. **Un solo `revisor`** si cabe en una lectura: "Auditoría. Tu trozo: todo."
   Si no cabe, pártelo por capacidades (`specs/`) y rutas críticas (`verificar.toml`) en
   trozos que juntos cubran todo lo que recibe datos de fuera. Uno es siempre transversal:
   quién puede hacer qué, en todas las rutas. Di cuántos salen y pregunta si van a la vez
   (antes) o de uno en uno (no agota la sesión de golpe, y se puede parar).
2. **Lanza un `revisor` por trozo**: "Auditoría. Tu trozo: <carpetas y specs>. Los demás
   los miran otros."
3. **Junta**: el mismo fallo en varios sitios es uno. **Reproduce los graves tú** antes de
   enseñarlos; lo que no se reproduce se dice como duda, no como fallo.
4. Enseña la lista por gravedad, y qué no se ha mirado. No arregles nada todavía: lo que
   acepte el humano va a "Siguiente" en `PLAN.md`, y lo que falle en silencio, a `/trampa`.
