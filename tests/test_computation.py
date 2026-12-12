import sqlite3
from contextlib import closing
from test_cli import Harness


class Computation(Harness):
    def setUp(self):
        super().setUp()
        self.config.update(evaluation="kernel-control", initial={"sample": [5, 6, 7]})
        self.config["population"] = self.config["population"][:1]
        self.config["profiles"]["lab"]["tools"] = ["compute"]
        self.config["limits"].update(rounds=1)
        self.create()

    def test_kernel_can_reproduce_and_cannot_mutate_history(self):
        self.assertEqual(self.call("run")["turns"], 1)
        key = self.events("experiment.computed")[0]["data"]["artifact"]
        r = self.call("inspect", "artifacts")[key]["content"]
        self.assertEqual(r["stdout"]["text"], "18 24 82\n")
        self.assertEqual(r["job"]["inputs"], {"sample": [5, 6, 7]})
        head = self.call("verify")
        replay = self.call("reproduce", key)
        self.assertTrue(replay["environment_matched"] and replay["outputs_matched"])
        self.assertEqual(self.call("verify"), head)
        self.call("reproduce", "sample", fails=True)

    def test_interrupted_settlement_retains_script_and_discards_effect(self):
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("""CREATE TRIGGER interrupt_compute BEFORE INSERT ON event
                      WHEN NEW.kind='experiment.computed'
                      BEGIN SELECT RAISE(ABORT,'interrupt after computation'); END""")
        self.call("run", fails=True)
        self.assertTrue(self.events("tool.staged")[0]["data"]["args"]["script"])
        self.assertFalse(self.events("experiment.computed"))
        self.assertEqual(list(self.call("inspect", "artifacts")), ["sample"])
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("DROP TRIGGER interrupt_compute")
        self.assertEqual(self.call("resume")["turns"], 1)
        self.assertEqual(len(self.events("experiment.computed")), 1)
        self.assertEqual(len(self.events("budget.consumed")), 2)
        self.call("verify")
