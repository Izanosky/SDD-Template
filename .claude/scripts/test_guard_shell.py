"""Pruebas de guard_shell.py. Cada caso con "Leccion" viene de un incidente real.

    python -m unittest discover -s .claude/scripts
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / "hooks" / "guard_shell.py"
sys.path.insert(0, str(HOOK.parent))
import guard_shell  # noqa: E402

SECRETOS_SI = [
    "cat backend/.env", "type backend\\.env", "Get-Content backend/.env", "grep KEY .env",
    "cp backend/.env /tmp/x", "cat .env.local", "cat .env-prod", "echo $MI_TOKEN",
    "echo ${DB_PASSWORD}", "Write-Output $env:MI_TOKEN", "echo %DB_PASSWORD%",
    "python -c \"import os; print(os.environ['MI_TOKEN'])\"",
    "node -e \"console.log(process.env.MI_TOKEN)\"", "printenv", "env | grep TOKEN", "set",
    "Get-ChildItem env:", "grep -e KEY .env", "grep -n TOKEN .env | head",
    # Leccion: con el patron dentro de la opcion se quitaba el .env.
    "grep -e. .env", "rg --regexp=. .env", "grep -f .env x",
    "cd app\nenv", "cat <<EOF; env\nx\nEOF",
    # Sin comillas en la marca, bash expande el secreto dentro del heredoc.
    "cat <<EOF\n$MI_TOKEN\nEOF",
]
SECRETOS_NO = [
    "cat backend/.env.example", "source backend/.venv/bin/activate", "grep -rn MI_TOKEN src",
    "git status", "env FOO=1 pytest",
    # Leccion: buscar el TEXTO ".env" no lee ningun .env.
    'grep -n "./.env" notas.txt', "rg '\\.env' docs",
    # Leccion: codigo dentro de un heredoc se leia como volcado.
    "python - <<'EOF'\nprint(fn(env))\nEOF",
    'git commit -m "no leer .env"',
]
PRE_COMMIT_SI = [
    "git commit --no-verify -m x", "git commit -n -m x", "git push --no-verify",
    "git -c core.hooksPath=/dev/null commit -m x", "git config --unset core.hooksPath",
    "cd app && git commit --no-verify -m x", "git.exe commit --no-verify -m x",
]
PRE_COMMIT_NO = [
    "git commit -m x", 'git commit -m "docs: bloquear --no-verify"', "git push -n",
    "git config core.hooksPath .githooks", "git log -n 5", "echo --no-verify",
]
DESTRUCTIVO_SI = [
    # Leccion: mato todos los node de la maquina.
    "taskkill /F /IM node.exe", "cd app\ntaskkill /IM python.exe /F", "pkill node",
    "Stop-Process -Name node -Force", "Get-Process node | Stop-Process",
    "git commit --amend --no-edit", "git push -f", "git push --force-with-lease",
    "git rebase main",
    # Leccion: "restaurar de HEAD" borra el trabajo sin commitear.
    "git checkout HEAD -- app/bridge.py", "git checkout .", "git restore app/bridge.py",
    "git reset --hard", "git clean -fd", "git stash drop",
]
DESTRUCTIVO_NO = [
    "taskkill /PID 4242 /F", "Get-Process -Id 4242 | Stop-Process", "git push origin main",
    'git commit -m "docs: no usar taskkill /IM ni --amend"',
    "cat > notas.sh <<'EOF'\ngit rebase main\nEOF", "git checkout -b prueba",
    "git restore --staged x", "git reset HEAD x", "git clean -n", "git stash",
]
DATOS_SI = [
    'psql -c "DROP TABLE usuarios"', 'psql "$URL" -c "truncate pedidos"',
    'docker exec -it db psql -U app -c "delete from pedidos;"',
    'mysql app -e "UPDATE usuarios SET activo = 0"',
    'sqlite3 app.db "DELETE FROM marcas; SELECT 1 FROM x WHERE id = 1"',
    'echo "DROP TABLE x" | psql', "psql <<'EOF'\nDROP SCHEMA public CASCADE;\nEOF",
    "npx prisma migrate reset --force", "dropdb app", "cd api && python manage.py flush",
    "redis-cli -n 0 FLUSHALL",
]
DATOS_NO = [
    'psql -c "SELECT * FROM usuarios"', 'psql -c "DELETE FROM pedidos WHERE id = 3"',
    'mysql app -e "UPDATE usuarios SET activo = 0 WHERE id = 3"',
    'grep -rn "DROP TABLE" migraciones', "cat > m.sql <<'EOF'\nDROP TABLE x;\nEOF",
    'git commit -m "psql: DROP TABLE en la migracion"', "psql -f migracion.sql",
    "npx prisma migrate dev", 'echo "prisma migrate reset"',
]


class GuardShell(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        (Path(d.name) / ".env.example").write_text("MI_TOKEN=\nDB_PASSWORD=\n", encoding="utf-8")
        self.addCleanup(setattr, guard_shell, "RAIZ", guard_shell.RAIZ)
        guard_shell.RAIZ = Path(d.name)

    def comprueba(self, funcion, si, no):
        for esperado, comandos in ((True, si), (False, no)):
            for c in comandos:
                with self.subTest(comando=c, esperado=esperado):
                    self.assertEqual(bool(funcion(c)), esperado)

    def test_secretos(self):
        self.comprueba(guard_shell.motivo, SECRETOS_SI, SECRETOS_NO)

    def test_saltarse_el_pre_commit(self):
        self.comprueba(guard_shell.salta_el_pre_commit, PRE_COMMIT_SI, PRE_COMMIT_NO)

    def test_sin_vuelta_atras(self):
        self.comprueba(guard_shell.destructivo, DESTRUCTIVO_SI, DESTRUCTIVO_NO)

    def test_borrar_datos(self):
        self.comprueba(guard_shell.borra_datos, DATOS_SI, DATOS_NO)

    def hook(self, entrada):
        return subprocess.run([sys.executable, str(HOOK)], input=entrada.encode(),
                              capture_output=True)

    def test_el_hook_entero(self):
        def con(c):
            return self.hook(json.dumps({"tool_input": {"command": c}}))
        self.assertEqual(con("printenv").returncode, 2)
        self.assertEqual((con("git status").returncode, con("git status").stdout), (0, b""))
        # Una entrada que no se entiende no se da por segura.
        self.assertEqual(self.hook("esto no es json").returncode, 2)
        r = con('psql -c "DROP TABLE x"')
        self.assertEqual(r.returncode, 0)
        self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"], "ask")


if __name__ == "__main__":
    unittest.main()
