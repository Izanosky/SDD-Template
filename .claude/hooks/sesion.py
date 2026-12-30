#!/usr/bin/env python3
"""SessionStart: si hay un cambio a medias, lo pone delante de Claude.

Lo que sale por stdout entra en el contexto. Se ejecuta al abrir, retomar, tras /clear y
tras compactar: asi el hilo no depende de que el resumen se acuerde de el. Sin nada en
curso no escribe nada, y no cuesta nada.
"""
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
TOPE = 4000


def en_curso(plan: str) -> str:
    """El apartado "Ahora" de PLAN.md, sin comentarios. Vacio si no hay nada."""
    plan = re.sub(r"<!--.*?-->", "", plan, flags=re.S)
    m = re.search(r"^## Ahora\s*\n(.*?)(?=^## |\Z)", plan, re.M | re.S)
    texto = m.group(1).strip() if m else ""
    return "" if re.fullmatch(r"(nada en curso\.?)?", texto, re.I) else texto


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        ahora = en_curso((RAIZ / "PLAN.md").read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return 0
    if not ahora:
        return 0
    if len(ahora) > TOPE:
        ahora = ahora[:TOPE] + "\n[cortado: sigue en PLAN.md]"
    print("Hay un cambio a medias. Esto dice \"Ahora\" en PLAN.md:\n\n" + ahora)
    r = subprocess.run(["git", "status", "--short"], cwd=RAIZ, capture_output=True)
    lineas = r.stdout.decode("utf-8", "replace").splitlines()
    if lineas:
        resto = f"\n[y {len(lineas) - 20} mas]" if len(lineas) > 20 else ""
        print("\nSin commitear:\n" + "\n".join(lineas[:20]) + resto)
    print("\nEs informacion, no un encargo: haz lo que pida el humano. Para seguir con el "
          "cambio, /construir.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
