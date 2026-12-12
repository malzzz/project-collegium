"""The measured test double is bound to loopback and is always synthetic."""

import json
import sqlite3
from contextlib import closing

from iib_fixture import Study, sse


class C0(Study):
    def setup_c0(self, actors=("x",), turns=3, workers=1, slots=4):
        self.setup_study(actors, len(actors), "S1", turns)
        self.phase_b = self.ledger
        self.ledger = self.tmp / "c0.sqlite"
        self.backend = json.loads(self.manifest.read_text())
        self.backend.update(workers=workers, slots=slots, deadline_ms=30000)
        self.pin()

    def pin(self):
        self.manifest.write_text(
            json.dumps({"series": "II-C.0", "profiles": {"mac": self.backend}})
        )
        status = self.call("phase-init", self.manifest, "--ii-c0", db=self.ledger)
        self.config["models"]["fixture"]["llama"]["manifest_sha256"] = status[
            "manifest_sha256"
        ]
        self.run_args = ["run", "--phase", self.ledger, "--allow-loopback"]

    def direct(self, **kwargs):
        body = dict(
            model="synthetic",
            messages=[
                dict(role="user", content=[dict(text=json.dumps({"agent": "test"}))])
            ],
            stream=True,
            max_tokens=8192,
        )
        path = self.tmp / "batch.json"
        path.write_text(
            json.dumps([dict(label="mock", body=json.dumps(body), **kwargs)])
        )
        return ["provider-probe", path, "--backend", "mac", "--allow-loopback"]

    def status(self):
        return self.call("phase-status", db=self.ledger)


class Provider(C0):
    def test_direct_eligibility_and_reconciliation(self):
        self.setup_c0()
        probe = self.direct()
        self.call(*probe[:-1], db=self.ledger, fails=True)
        self.call(*probe, db=self.phase_b, fails=True)
        self.call(*self.direct(worker=3), db=self.ledger, fails=True)
        self.assertEqual(len(self.raw), 0)
        out = self.call(*self.direct(), db=self.ledger)
        self.assertEqual(out["ledger"]["observed"], [1, 73, 21])
        self.assertEqual(out["ledger"]["active"], 0)
        self.assertEqual(self.status()["stages"]["direct"]["used"], 1)
        self.call("phase-seal", db=self.ledger)
        self.call(*probe, db=self.ledger, fails=True)
        self.assertEqual(len(self.raw), 1)

    def test_cancel_error_and_malformed_usage(self):
        self.setup_c0()
        for data in [
            sse([], usage=(73, 21)),
            b"data: {",
            503,
            sse([], usage=None),
            sse([], usage=(73, -1)),
        ]:
            self.reply = lambda *_, data=data: data
            self.call(
                *self.direct(cancel=data == sse([], usage=(73, 21))), db=self.ledger
            )
        self.assertEqual(self.status()["charged"], [5, 5 * 73, 5 * 8192, 5 * 30000])
        self.assertEqual(self.status()["observed"], [0, 0, 0])
        with closing(sqlite3.connect(self.ledger)) as db:
            self.assertEqual(
                db.execute(
                    "select count(*) from entries where backend='mac' and worker=0 and session is not null"
                ).fetchone(),
                (5,),
            )

    def test_reject_drift_before_generation(self):
        self.setup_c0()
        for field, wrong in [
            ("build", "b1-deadbee"),
            ("slot_tokens", 262144),
            ("template_sha256", "a" * 64),
            ("slots", 1),
        ]:
            orig = self.backend.copy()
            self.backend[field] = wrong
            self.ledger = self.tmp / (field + ".sqlite")
            self.pin()
            self.call(*self.direct(), db=self.ledger, fails=True)
            self.assertEqual(self.status()["charged"][0], 0)
            self.backend = orig
        self.assertFalse(self.raw)
