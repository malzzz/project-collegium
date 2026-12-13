"""Mac operator inventory for the supplied GGUF v3 files. Keep output private."""

import struct
import hashlib
import os
import sys
import json
import collections


def inspect(path):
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
    for _ in range(nt):
        string()
        nd = u("I")
        f.seek(nd * 8, 1)
        ts[u("I")] += 1
        u("Q")
    f.close()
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
    for path in sys.argv[1:]:
        inspect(path)
