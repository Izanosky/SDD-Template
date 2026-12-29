---
name: trampa
description: Convierte algo que falla en silencio en un requisito con un test que lo vigila. Usar cuando aparezca un comportamiento que se rompe sin avisar, un "ojo con esto" o un fallo que ya habia pasado antes.
---

# Trampa

Una trampa apuntada en una lista depende de que alguien la lea en el momento justo. Una
trampa con un test salta sola. Por eso **no hay fichero de trampas**: cada una acaba
donde se cumple.

1. **Reprodúcela** con un test que falle. Si no consigues reproducirla, investiga la
   causa antes de tocar nada; no la des por entendida.
2. **Elige dónde vive**, lo más arriba posible:

   | Es… | Acaba en |
   |---|---|
   | algo que el software debe hacer o evitar | requisito `[silencioso]` en la spec de su capacidad, con su test |
   | un estado que nunca debería darse | el tipo o la base de datos lo impide; si no se puede, una comprobación que falle con ruido |
   | una forma de escribir código que siempre acaba mal | una regla de lint |
   | un comando peligroso | un hook o un permiso |
   | un límite de fuera (un plan, una API) | `docs/decisiones.md`, y un test con ese límite |
   | nada de lo anterior | un comentario en la línea exacta del código, con el porqué |

3. **Que deje de ser silenciosa**: además del test, si puede pasar en producción, que
   deje un error visible.
4. **Busca hermanas**: el mismo patrón en el resto del código. Enséñalas al humano antes
   de arreglarlas.
5. Si cambia lo que promete una spec, enséñale el requisito al humano antes de seguir.
