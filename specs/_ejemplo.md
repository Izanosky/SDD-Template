# Rachas

<!-- Ejemplo del formato. Los ficheros que empiezan por _ no se comprueban. -->

Cuenta los días seguidos que el usuario cumple un hábito. No cubre los recordatorios
(`recordatorios.md`).

## Requisitos

- **RACHA-1** — Marcar un hábito hoy, si ayer también se marcó, suma 1 a la racha.
- **RACHA-2** — Un día entero sin marcar deja la racha a 0. El día en curso no cuenta
  como fallado hasta que termina.
- **RACHA-3** [silencioso] — El día es el del usuario, no el de UTC: marcar a las 23:30
  en Madrid cuenta para ese día. *Si falla, la racha se corta sin ningún error.*
- **RACHA-4** — Marcar dos veces el mismo día no cambia nada.
- **RACHA-5** [manual: depende del dispositivo] — La racha se ve en el widget del móvil.

## Fuera

- Recuperar rachas perdidas.

<!-- Reglas:
- Un fichero por capacidad. Dice lo que el software hace hoy, no su historia.
- Los tests citan el número: `test_racha_3_dia_local` o `// RACHA-3`.
  `bash .claude/verificar.sh --cierre` falla si falta alguno o si sobra una cita.
- Los números no se reutilizan ni se renumeran.
-->
