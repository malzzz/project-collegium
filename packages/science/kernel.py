"""Trusted bootstrap. Install the syscall allowlist before reading the job."""

import ctypes as c
import errno
import json
import math
import os
import random
import statistics
import sys

sys.path.append("/opt/math")
import numpy as np
import sympy as sp
import mpmath

# Only the read-only runtime is mounted. In particular there is no procfs,
# writable volume, device tree, host cwd, network, clone or second exec.
sec = c.CDLL("libseccomp.so.2")
sec.seccomp_init.restype = c.c_void_p
sec.seccomp_init.argtypes = [c.c_uint32]
sec.seccomp_load.argtypes = [c.c_void_p]
sec.seccomp_rule_add.argtypes = [c.c_void_p, c.c_uint32, c.c_int, c.c_uint]
sec.seccomp_syscall_resolve_name.argtypes = [c.c_char_p]
ctx = sec.seccomp_init(0x00050000 | errno.EPERM)  # SCMP_ACT_ERRNO
if not ctx:
    raise SystemExit(120)
for name in (
    "read write close fstat newfstatat statx lseek openat readlink readlinkat "
    "access faccessat getdents64 getcwd fcntl dup dup2 dup3 pread64 "
    "mmap mprotect munmap mremap madvise brk "
    "rt_sigaction rt_sigprocmask rt_sigreturn sigaltstack futex "
    "clock_gettime clock_nanosleep nanosleep gettimeofday getrandom "
    "getpid gettid getuid geteuid getgid getegid getrusage sched_yield "
    "exit exit_group"
).split():
    number = sec.seccomp_syscall_resolve_name(name.encode())
    if number < 0 or sec.seccomp_rule_add(ctx, 0x7FFF0000, number, 0) != 0:
        raise SystemExit(121)
if sec.seccomp_load(ctx) < 0:
    raise SystemExit(122)
print(
    json.dumps(
        dict(
            python=sys.version.split()[0],
            numpy=np.__version__,
            sympy=sp.__version__,
            mpmath=mpmath.__version__,
            seccomp=True,
        )
    ),
    flush=True,
)
job = json.load(sys.stdin)
seed = job["seed"]
random.seed(seed)
np.random.seed(seed)
scope = dict(
    __name__="__main__",
    np=np,
    sp=sp,
    math=math,
    statistics=statistics,
    random=random,
    seed=seed,
    inputs=job["inputs"],
)
exec(compile(job["script"], "<experiment>", "exec"), scope)
