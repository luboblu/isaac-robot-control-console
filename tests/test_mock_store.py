import os
import tempfile
import time
import unittest
from pathlib import Path

os.environ["SIMULATOR_MODE"] = "mock"

from backend.main import RobotStore


class MockStoreTests(unittest.TestCase):
    def make_store(self):
        directory = tempfile.TemporaryDirectory()
        store = RobotStore(Path(directory.name) / "test.db")
        self.addCleanup(directory.cleanup)
        return store

    def test_target_and_start_move_robot(self):
        store = self.make_store()
        self.assertEqual(store.state["status"], "idle")

        success, _ = store.set_target(60, 36)
        self.assertTrue(success)
        success, _ = store.command("start")
        self.assertTrue(success)

        store.last_tick = time.monotonic() - 1.0
        store.tick()

        self.assertEqual(store.state["status"], "moving")
        self.assertGreater(store.state["x"], 18.0)
        self.assertGreater(store.state["y"], 24.0)

    def test_invalid_target_is_rejected(self):
        store = self.make_store()
        success, message = store.set_target(101, 36)

        self.assertFalse(success)
        self.assertIn("超出", message)


if __name__ == "__main__":
    unittest.main()