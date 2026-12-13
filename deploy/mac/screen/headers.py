"""Mac operator inventory for the supplied GGUF v3 files. Keep output private."""

import struct
import hashlib
import os
import sys
import json
import collections
import re


def layout(entries, size):
    """Aggregate on-disk spans, including alignment, without reading weights."""
    groups = collections.Counter()
    entries = sorted(entries)
    for i, (start, name, shape, kind) in enumerate(entries):
        end = entries[i + 1][0] if i + 1 < len(entries) else size
        if not 0 <= start < end <= size:
            raise ValueError("invalid tensor span")
        family = re.sub(r"^blk\.\d+\.", "blk.*.", name)
        groups[family, shape, kind, end - start] += 1
    return [
        dict(family=f, shape=d, kind=k, bytes_per_tensor=n, count=count)
        for (f, d, k, n), count in sorted(groups.items())
    ]


def inspect(path, *, spans=False):
    f = open(path, "rb")

    def u(fmt):
        return struct.unpack("<" + fmt, f.read(struct.calcsize("<" + fmt)))[0]

    def string():
        return f.read(u("Q")).decode(errors="replace")

    def val(t):
        if t == 8:
            return string()
        if t == 9:
            kind = u("I")
            n = u("Q")
            start = f.tell()
            if kind == 8:
                for i in range(n):
                    f.seek(u("Q"), 1)
            else:
                f.seek(
                    n
                    * struct.calcsize("<" + "B b H h I i f ? x x Q q d".split()[kind]),
                    1,
                )
            end = f.tell()
            f.seek(start)
            return dict(
                n=n, type=kind, digest=hashlib.sha256(f.read(end - start)).hexdigest()
            )
        return u("B b H h I i f ? x x Q q d".split()[t])

    if f.read(4) != b"GGUF":
        raise ValueError("invalid header")
    ver = u("I")
    nt = u("Q")
    n = u("Q")
    data = {}
    if ver != 3:
        raise ValueError("unexpected GGUF revision")
    for _ in range(n):
        k = string()
        data[k] = val(u("I"))
    ts = collections.Counter()
    entries = []
    for _ in range(nt):
        name = string()
        dims = tuple(u("Q") for _ in range(u("I")))
        kind = u("I")
        ts[kind] += 1
        entries.append((u("Q"), name, dims, kind))
    alignment = data.get("general.alignment", 32)
    start = (f.tell() + alignment - 1) // alignment * alignment
    f.close()
    if spans:
        print(
            json.dumps(
                dict(
                    file=os.path.basename(path),
                    tensors=layout(entries, os.stat(path).st_size - start),
                )
            )
        )
        return
    print(
        json.dumps(
            dict(
                file=path,
                bytes=os.stat(path).st_size,
                mtime=os.stat(path).st_mtime_ns,
                version=ver,
                nt=nt,
                types=ts,
                data=data,
            )
        ),
        flush=True,
    )


if __name__ == "__main__":
    spans = sys.argv[1:2] == ["--layout"]
    for path in sys.argv[2 if spans else 1 :]:
        inspect(path, spans=spans)
