"""Generate controls. Does not open a socket or call a model."""

import argparse
import json
from pathlib import Path

MANIFEST = json.loads(
    (Path(__file__).resolve().parents[2] / "deploy/qwen4/manifest.json").read_text()
)
PROBE = {
    "type": "function",
    "function": {
        "name": "probe",
        "description": "Measure a synthetic apparatus.",
        "parameters": {
            "type": "object",
            "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}},
            "required": ["x", "y"],
            "additionalProperties": False,
        },
    },
}
NOTE = {
    "type": "function",
    "function": {
        "name": "note",
        "description": "Write a short observation.",
        "parameters": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
        },
    },
}


def case(label, text, output, thinking=0, stream=True, history=None, **kwargs):
    body = dict(
        model=MANIFEST["alias"],
        messages=[
            {"role": "system", "content": "Study synthetic data only. Be concise."},
            *(history or []),
            {"role": "user", "content": text},
        ],
        stream=stream,
        max_tokens=output,
        temperature=1.0 if thinking else 0.7,
        top_p=0.95 if thinking else 0.8,
        top_k=20,
        min_p=0,
        presence_penalty=0 if thinking else 1.5,
        repeat_penalty=1,
        seed=1719,
        chat_template_kwargs=dict(
            enable_thinking=bool(thinking),
            reasoning_effort="low" if thinking else "off",
            preserve_thinking=True,
        ),
        reasoning_budget_tokens=thinking,
        cache_prompt=True,
        **kwargs,
    )
    if stream:
        body["stream_options"] = {"include_usage": True}
    return {
        "label": label,
        "body": json.dumps(body, ensure_ascii=False, separators=(",", ":")),
    }


def initial():
    return [
        case("ordinary", "Give only the result of 29 plus 34.", 48, stream=False),
        case(
            "reasoning",
            "What is the smallest positive inverse of 37 modulo 101? Give the integer and a one-line check.",
            384,
            215,
        ),
        case(
            "structured",
            "请把这组整数从小到大排序。Return JSON with key sorted and integer array. [4,-2,1,3]",
            160,
            response_format={"type": "json_object"},
        ),
        case(
            "parallel-tools",
            "Call probe twice in this reply at (3,5) and (7,8). No prose.",
            384,
            112,
            tools=[PROBE, NOTE],
            parallel_tool_calls=True,
        ),
    ]


def corpus():
    history = [
        {"role": "user", "content": "Measure (4,9)"},
        {
            "role": "assistant",
            "content": "",
            "tool_calls": [
                {
                    "id": "Q0abc123",
                    "type": "function",
                    "function": {
                        "name": "probe",
                        "arguments": json.dumps({"x": 4, "y": 9}),
                    },
                }
            ],
        },
        {
            "role": "tool",
            "tool_call_id": "Q0abc123",
            "content": '{"value":35,"synthetic":true}',
        },
    ]
    text = " ".join(f"row {i}: x={i % 97}, y={i % 17}" for i in range(720))
    return [
        case(
            "unicode",
            "Δf(x) ≡ λ² mod 101. 猫と犬. اكتب الرقم ٧. 👩🏽‍🔬. Reply ONLY with OK.",
            48,
        ),
        case(
            "code-json",
            'data={"a":[i**2 % 7 for i in range(12)]}\nprint(data["a"][-1])\nGive only stdout.',
            72,
        ),
        case(
            "tool-result",
            "Report only the measured value from the tool.",
            64,
            history=history,
            tools=[PROBE, NOTE],
        ),
        case("long", text + "\nReturn only the last row.", 56),
        case("repeat", text + "\nReturn only the last row.", 56),
        case(
            "output-limit",
            "List all 500 integers starting with 1 and ending at 500.",
            5,
        ),
        dict(
            case(
                "disconnect",
                "Explain why the squares modulo 11 are not evenly distributed.",
                100,
                50,
            ),
            cancel=True,
        ),
        dict(case("context-rejection", text * 2, 2), reject_context=True),
    ]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    args.destination.mkdir(parents=True, exist_ok=True)
    for name, generate in [("initial", initial), ("corpus", corpus)]:
        (args.destination / (name + ".json")).write_text(
            json.dumps(generate(), ensure_ascii=False, indent=2)
        )
