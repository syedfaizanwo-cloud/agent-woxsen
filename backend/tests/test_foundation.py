import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest


class FoundationTests(unittest.TestCase):
    def test_fresh_migration_and_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.db"
            env = dict(os.environ, AGENTLOCK_DATABASE_URL="sqlite:///" + path.as_posix())

            def run(*args):
                return subprocess.check_output([sys.executable, *args], env=env, text=True,
                                               cwd=Path(__file__).resolve().parents[1])

            run("-c", "from app import health, HTTPException\ntry: health()\nexcept HTTPException as e: assert e.status_code == 503\nelse: raise AssertionError()")
            run("-m", "alembic", "upgrade", "head")
            read = "import json; from app import health, registry; assert health()['status']=='ready'; print(json.dumps(registry()))"
            first = json.loads(run("-c", read))
            self.assertEqual([a["id"] for a in first], ["database", "email", "finance"])
            with sqlite3.connect(path) as conn:
                conn.execute("UPDATE agents SET name='Restart probe' WHERE id='email'")
            conn.close()
            run("-m", "alembic", "upgrade", "head")
            self.assertEqual(json.loads(run("-c", read))[1]["name"], "Restart probe")
