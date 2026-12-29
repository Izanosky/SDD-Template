---
paths:
  - "**/*.{tsx,jsx,vue,svelte,astro,html,css,scss}"
---

# Interfaz

Cada punto salió de una entrega rechazada en un proyecto real.

- El aspecto sale de `docs/diseno.md`, si existe, y de sus tokens: ni valores
  sueltos ni animaciones que el diseño no pida.
- Nunca un spinner indefinido: se dice qué se espera y por qué.
- Un solo envío a la vez por acción: el botón queda inactivo mientras dura.
- Un refresco fallido conserva los datos que ya había. Al volver atrás se
  restauran el scroll y el estado de la vista. Todo se vacía al cerrar sesión.
- El estado del servidor no se duplica en estado local.
- Las respuestas de la API se validan al entrar: otra forma da "respuesta
  inesperada", nunca una pantalla rota.
- Sin `innerHTML`, `dangerouslySetInnerHTML` ni `eval` con datos de fuera.
- `localStorage` puede fallar (ventana privada, cuota): siempre en `try/catch`.
- Los tests miran lo que ve el usuario (textos, roles), no la estructura.
- El foco vuelve a su sitio al cerrar un diálogo.
- Antes de dar por hecha una pantalla, mírala: claro y oscuro si existen, 1280 y
  390 px, con datos normales y con el peor caso (nombre larguísimo, lista vacía).
  Navegador aislado, no el del humano. Las capturas van a una carpeta temporal.
