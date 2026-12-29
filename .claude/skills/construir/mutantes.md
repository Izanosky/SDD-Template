# Mutantes

La herramienta rompe el código a propósito y mira si algún test se entera. Un
**superviviente** es una rotura que nadie notó. Es una pregunta, no un fallo.

## Qué hacer con los supervivientes

Una sola pasada. Para cada uno, elige:

- **Falta un test**: el usuario notaría esa rotura. Escribe el test, rompe esa línea a
  mano, míralo caer y restaura la línea.
- **Falta un requisito**: la rotura importa, pero ninguna spec habla de ello.
  Pregunta al humano.
- **Da igual**: un log, un mensaje, un equivalente. Se deja, sin justificarlo por
  escrito.

Si son muchos, empieza por los de requisitos `[silencioso]` y enseña el resto al humano
en una línea. Añadir tests no relanza la herramienta: solo lo hace cambiar el código
crítico. Para repetirla de todos modos, `--sin-cache`.

## Al montar la herramienta

- Un mutante por línea y solo en los ficheros que cambian. Más cantidad no encuentra
  más fallos: entierra los que importan.
- **Demuestra que sabe fallar**: con una función sin tests tienen que salir
  supervivientes.
- La carpeta de trabajo (`mutants/`, `.stryker-tmp/`), fuera de git, del lint y de los
  tests.
- **Windows**: `mutmut` no funciona en nativo (usa `cosmic-ray`) y Stryker necesitó
  `--concurrency 2`.
- **`cosmic-ray`** puede dar por muerto lo que no ha probado:
  - llama al Python del entorno por su ruta absoluta. *Con `python` a secas, todos
    salían muertos sin ejecutar un test*;
  - trata `INCOMPETENT` como error: el test no llegó a ejecutarse;
  - muta el fichero en su sitio. `verificar.sh` guarda el original y lo devuelve aunque
    la herramienta se corte; lanzada por tu cuenta, no tienes esa red;
  - no muta textos ni expresiones regulares.
- Una copia con `node_modules` o `.venv` enlazado se borra quitando antes el enlace.
  *Un `rm -rf` lo atravesó y casi vacía el original.*
