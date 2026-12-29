#!/usr/bin/env bash
# Lanza un script con el primer Python 3.11+ que arranque.
#   bash .claude/hooks/py.sh .claude/hooks/guard_shell.py
#
# Por qué existe: un hook cuyo intérprete no existe es un error NO bloqueante
# para Claude Code, así que el comando que debía vigilar pasa. Aquí, sin
# intérprete, se sale con 2, que en un PreToolUse bloquea.
#
# El intérprete encontrado se recuerda: probarlo en cada comando de terminal
# duplicaba lo que tarda el hook. En Windows, `python` y `python3` pueden ser un
# acceso directo a la tienda, y el Python de uv se llama python3.NN.
sirve() { "$1" -c 'import sys; sys.exit(sys.version_info < (3, 11))' >/dev/null 2>&1; }

nota="$(cd "$(dirname "$0")/.." && pwd)/.verificar/python"
if [ -r "$nota" ]; then
  read -r c < "$nota"
  # Si se ha desinstalado, se busca otra vez.
  [ -x "$c" ] && exec "$c" "$@"
fi

for c in "${PYTHON:-}" python3 python py python3.15 python3.14 python3.13 python3.12 python3.11 \
         "$(command -v uv >/dev/null 2>&1 && uv python find '>=3.11' 2>/dev/null)"; do
  [ -n "$c" ] || continue
  if sirve "$c"; then
    real="$("$c" -c 'import sys; print(sys.executable.replace(chr(92), "/"))' | tr -d '\r')"
    mkdir -p "$(dirname "$nota")" && printf '%s\n' "$real" > "$nota"
    exec "$c" "$@"
  fi
done
echo ".claude/hooks/py.sh: no hay un Python 3.11+ que arranque; se bloquea por seguridad. Instálalo, por ejemplo, con: uv python install" >&2
exit 2
