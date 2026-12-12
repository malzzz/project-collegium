import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments/iic0"))
from history_audit import check_prompt
from outputs import tables
from tool_audit import replay


class Replay(unittest.TestCase):
    def test_formal_schema_replay_classifies_without_disclosing(self):
        tool = dict(
            function=dict(
                name="compute",
                parameters=dict(
                    type="object",
                    properties=dict(
                        script=dict(type="string", maxLength=4096),
                        seed=dict(type="integer", minimum=0),
                    ),
                    required=["script"],
                ),
            )
        )
        calls = [
            dict(name="compute", args=a)
            for a in (
                dict(script="print(1)"),
                dict(script="x" * 4097),
                {},
                dict(script="test", seed="4"),
                dict(script="x", seed=-1),
            )
        ]
        calls.append(dict(name="other", args={}))
        self.assertEqual(
            replay([dict(tools=[tool], calls=calls)])[0],
            [
                "valid",
                "script_length",
                "required",
                "coercion",
                "minimum",
                "unknown_name",
            ],
        )

    def test_labelled_output_is_not_unlabelled_or_ambiguous(self):
        a = "A = [0,1,2,3,4,5,6,7]"
        b = "B = (7,6,5,4,3,2,1,0)"
        self.assertEqual(
            tables(a + " " + b), {"A": tuple(range(8)), "B": tuple(reversed(range(8)))}
        )
        self.assertEqual(tables(a + "\n" + b.replace("B", "A")), {})
        self.assertEqual(tables(a[4:]), {})
        self.assertEqual(tables("A = [1,2]"), {})
        self.assertEqual(tables("A = [0,1,2,3,4,5,6,7)"), {})

    def test_template_diagnostic_tracks_prior_tool_arguments(self):
        body = dict(
            messages=[
                dict(role="system", content="first"),
                dict(
                    role="assistant",
                    reasoning_content="a check",
                    content="answer",
                    tool_calls=[
                        dict(
                            function=dict(
                                name="discover",
                                arguments='{"targets":[1,2],"kind":"map"}',
                            )
                        )
                    ],
                ),
                dict(role="tool", content="staged"),
            ]
        )
        actual = "first a check answer <function=discover>\n<parameter=kind>\nmap\n</parameter>\n<parameter=targets>\n[1, 2]\n</parameter>\n</function> staged"
        result = check_prompt(body, actual)
        self.assertEqual(result["argument"], 2)
        self.assertEqual(result["reasoning"], 1)
        self.assertNotIn("argument_missing", result)
        broken = check_prompt(
            body, actual.replace("a check", "").replace("[1, 2]", "[2]")
        )
        self.assertEqual(
            (broken["argument_missing"], broken["reasoning_missing"]), (1, 1)
        )
