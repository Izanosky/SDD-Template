#!/usr/bin/env bash
# Verifica el proyecto (pasos en verificar.toml). Con --cierre, todo.
aqui="$(cd "$(dirname "$0")" && pwd)"
exec bash "$aqui/hooks/py.sh" "$aqui/scripts/verificar.py" "$@"
