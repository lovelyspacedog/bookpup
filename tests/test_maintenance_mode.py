import tempfile
import unittest
from pathlib import Path

import lib.core as core
import lib.maintenance_mode as maintenance_mode


class MaintenanceModeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        core.CONFIG_DIR = base / "cfg"
        core.ensure_dirs()
        maintenance_mode._EVENTS_FILE = core.CONFIG_DIR / "deploy_rollout.json"
        maintenance_mode.reset_for_tests()

    def tearDown(self) -> None:
        maintenance_mode.reset_for_tests()
        self.tmp.cleanup()

    def test_inactive_below_threshold(self) -> None:
        now = 1_700_000_000.0
        maintenance_mode.record_deploy_commits(["a"], now=now)
        maintenance_mode.record_deploy_commits(["b"], now=now + 1)
        self.assertFalse(maintenance_mode.is_maintenance_active(now=now + 2))

    def test_active_at_threshold(self) -> None:
        now = 1_700_000_000.0
        maintenance_mode.record_deploy_commits(["a", "b", "c"], now=now)
        self.assertTrue(maintenance_mode.is_maintenance_active(now=now))
        fields = maintenance_mode.public_fields(now=now)
        self.assertTrue(fields["maintenance_mode"])
        self.assertIn("maintenance_message", fields)

    def test_prunes_outside_window(self) -> None:
        now = 1_700_000_000.0
        maintenance_mode.record_deploy_commits(["a", "b", "c"], now=now)
        self.assertFalse(
            maintenance_mode.is_maintenance_active(now=now + maintenance_mode.WINDOW_SECONDS + 1)
        )

    def test_persists_across_reset_load(self) -> None:
        now = 1_700_000_000.0
        maintenance_mode.record_deploy_commits(["x", "y", "z"], now=now)
        maintenance_mode.reset_for_tests()
        self.assertTrue(maintenance_mode.is_maintenance_active(now=now + 5))


class MaintenanceIndexTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        core.CONFIG_DIR = base / "cfg"
        core.ensure_dirs()
        maintenance_mode._EVENTS_FILE = core.CONFIG_DIR / "deploy_rollout.json"
        maintenance_mode.reset_for_tests()
        import threading
        import sys
        from http.server import ThreadingHTTPServer

        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from lib.server import Handler

        core.CONFIG_FILE = core.CONFIG_DIR / "config.json"
        core.CONFIG_FILE.write_text(
            '{"username":"book","password":"secret","irc_server":"h","irc_port":6667}'
        )
        core._config = None
        Handler.config = core.load_config()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.http_thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.http_thread.start()
        self.base = f"http://127.0.0.1:{self.port}"

    def tearDown(self) -> None:
        maintenance_mode.reset_for_tests()
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()
        core._config = None

    def test_index_stays_full_app_during_maintenance(self) -> None:
        import time
        import urllib.request

        now = time.time()
        maintenance_mode.record_deploy_commits(["a", "b", "c"], now=now)
        with urllib.request.urlopen(self.base + "/", timeout=5) as resp:
            html = resp.read().decode()
        self.assertIn('id="app-shell"', html)
        self.assertIn("bp-maintenance-banner", html)


if __name__ == "__main__":
    unittest.main()