"""Only the approved identifiers and measurements enter the offline reader."""

import sys
import tempfile
import unittest
from pathlib import Path

from test_cli import ROOT

sys.path.insert(0, str(ROOT / "experiments/iic0"))
from campaign import table
from viewer import META, STEP, dataset, export


class Viewer(unittest.TestCase):
    def test_projection_is_numeric_and_unknown_is_not_zero(self):
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            summary = {k: 1 for k in META}
            summary.update(run="wheel-a", effort="high", unapproved="PRIVATE_NOTE")
            (d / "trajectories.csv").write_text(table([summary]))
            item = {k: 1 for k in STEP}
            item.update(
                run=summary["run"],
                actor="r0",
                generated=None,
                fresh_input=None,
                hidden="PRIVATE_VALUE",
            )
            (d / "curves.csv").write_text(table([item]))
            (d / "activity.csv").write_text(
                table([dict(entry=1, script="PRIVATE_SCRIPT", denied=2)])
            )
            data = dataset(d)
            row = dict(zip(data["columns"], data["runs"][0]["rows"][0], strict=True))
            self.assertIsNone(row["generated"])
            self.assertEqual(row["denied"], 2)
            html = export(d)
            self.assertNotIn("PRIVATE", html)
            self.assertIn("default-src 'none'", html)
            item.update(actor="</script>")
            (d / "curves.csv").write_text(table([item]))
            with self.assertRaises(ValueError):
                export(d)
