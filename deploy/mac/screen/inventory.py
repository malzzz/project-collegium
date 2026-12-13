"""Generate a pinned, content-free deployment set from private headers and SHA-256 records."""

from collections import Counter
from pathlib import Path
import hashlib
import json
import re
import sys

HERE = Path(__file__).resolve().parent
# Each tuple is (file prefix, advertised variant, physical GPU, load group, first world).
FILES = dict(
    stock=("models/Qwen4-35B-A3B-UD-", "UD-Q4_K_M", 0, 1, 660041),
    swift=("models/Swift-Qwen4-", "Q4_K_XL", 1, 1, 660047),
    cap=("Downloads/ThinkingCap-", "Q4_K_M", 2, 1, 660041),
    inkling=("Downloads/Inkling-2-Mini-", "UD-Q8_K_XL", 3, 1, 660047),
    lean=("Downloads/LeanQwen-", "Q4_K_M", 1, 2, 660047),
    deckard=("Downloads/Qwen4-35B-A3B-Heavy-Deckard-", "Q4_K_M", 3, 2, 660041),
)


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def inventory(root):
    rows = [json.loads(l) for l in (root / "header.jsonl").read_text().splitlines()]
    sha = dict(
        re.findall(
            r"SHA256\(([^)]+)\)= ([a-f0-9]{64})", (root / "digests.txt").read_text()
        )
    )
    master = json.loads((HERE.parent / "manifest.json").read_text())["profiles"]["mac"]
    profiles = {}
    for key, (prefix, quant, gpu, batch, first) in FILES.items():
        parts = sorted(
            (r for r in rows if r["file"].startswith(prefix)), key=lambda r: r["file"]
        )
        header = parts[0]["data"]
        arch = header["general.architecture"]
        if len(parts) != header.get("split.count", 1) or any(
            p["version"] != 3
            or p["data"].get("split.no", 0) != i
            or quant not in p["file"]
            for i, p in enumerate(parts)
        ):
            raise ValueError("incomplete checkpoint")
        if arch != ("inkling2_loop" if key == "inkling" else "qwen4exp"):
            raise ValueError("unexpected architecture")
        shards = [
            dict(file=p["file"], bytes=p["bytes"], sha256=sha[p["file"]]) for p in parts
        ]
        if key == "stock" and [p["sha256"] for p in shards] != [
            p["sha256"] for p in master["shards"]
        ]:
            raise ValueError("stock has changed")
        bundle = digest("".join(p["sha256"] for p in shards))
        template = header["tokenizer.chat_template"]
        tensors = Counter()
        for p in parts:
            tensors.update(p["types"])
        tok = {k: v for k, v in header.items() if k.startswith("tokenizer.ggml.")}
        info = {
            k: master[k]
            for k in (
                "gpu",
                "system",
                "compiler",
                "port",
                "build",
                "engine",
                "engine_revision",
                "server_sha256",
                "patch_sha256",
                "kernel_list_sha256",
                "transport",
                "server_defaults",
                "kv",
                "batch",
                "ubatch",
                "threads",
                "checkpoints",
                "reasoning_format",
            )
        }
        info.update(
            workers=1,
            slots=1,
            slot_tokens=131072,
            deadline_ms=240000,
            gpu_index=gpu,
            group=batch,
            first_world=first,
            alias=f"collegium-{key}-{bundle[:8]}",
            shards=shards,
            weights_revision=bundle,
            architecture=arch,
            embedded_name=header["general.name"],
            quant=quant,
            gguf_type=header["general.file_type"],
            tensor_types=dict(tensors),
            advertised=header[arch + ".context_length"],
            blocks=header[arch + ".block_count"],
            experts=header[arch + ".expert_count"],
            routed=header[arch + ".expert_used_count"],
            sampling_metadata={
                k.split(".")[-1]: round(v, 6)
                for k, v in header.items()
                if k.startswith("general.sampling.")
            },
            template_sha256=digest(template.strip()),
            embedded_template_sha256=digest(template),
            tokenizer_revision=digest(
                json.dumps(tok, sort_keys=True, separators=(",", ":"))
            ),
            tokenizer=dict(
                model=tok["tokenizer.ggml.model"],
                pre=tok["tokenizer.ggml.pre"],
                vocab=tok["tokenizer.ggml.tokens"]["n"],
                add_bos=tok["tokenizer.ggml.add_bos_token"],
                tokens=tok["tokenizer.ggml.tokens"]["digest"],
                merges=tok["tokenizer.ggml.merges"]["digest"],
            ),
            reasoning="native high, 0.9"
            if key == "inkling"
            else "high, 1536 requested per block, preserve",
            parser="Inkling native PEG, JSON blocks"
            if key == "inkling"
            else "Qwen Jinja tools",
        )
        if key == "inkling":
            info["loop"] = {
                k.split(".")[-1]: v
                for k, v in header.items()
                if k.startswith(arch + ".loop.")
            }
        profiles[key] = info
    return dict(series="II-C.0-E", profiles=profiles)


if __name__ == "__main__":
    print(json.dumps(inventory(Path(sys.argv[1])), indent=2))
