# Bounded scientific computation

A profile can explicitly grant `compute`. No normal Pi filesystem or programming tools are loaded. A request contains Python source (4,096 bytes), an optional seed and up to four authorized artifact IDs. The Rust broker resolves IDs exactly as for retrieval and enforces 16 KiB for the full serialized job. The `inputs` dictionary is a copy. The isolated Python 3.12 interpreter also has `math`, `statistics`, `random`, `np` (NumPy), `sp` (SymPy) and `seed`. Seed controls Python random and NumPy's legacy random state. It does not promise deterministic execution.

## Trust and limits

Rust settles validated intents in roster order. It invokes prlimit and [Bubblewrap](https://github.com/containers/bubblewrap) directly with fixed arguments, empty environment and new user, PID, mount, network and other namespaces. It drops capabilities, disables nested user namespaces and mounts a small read-only runtime. No shell, host working directory, user homes, devices, procfs, credentials, service sockets or writable volume are provided. The interpreter runs isolated without site initialization. Only Python standard library, selected packages, their runtime libraries and the bootstrap are trusted. Program input crosses stdin after the trusted bootstrap installs an allowlist using [libseccomp](https://man7.org/linux/man-pages/man2/seccomp.2.html). The same syscall restrictions apply to native extensions. They exclude sockets, process creation, further exec, mount, ptrace and service management. Resource controls are independent of Python cooperation.

| Scope | Limit |
| --- | --- |
| Per invocation | [Hard CPU](https://man7.org/linux/man-pages/man2/getrlimit.2.html) 2 s including imports, address space 512 MiB, 96 FDs, zero regular-file growth and no core dump |
| Parent | 5 s wall deadline, kill on timeout, bounded pipe readers, 4,096 bytes retained on each stream |
| Institution | Each call consumes one tool slot, each script runs serially. Wave settlement time can grow with the number of tools. |
| Persistent effects | One immutable artifact and next-grant receipt per executed call. No access to institutional writes. |

Sandbox initialization failure aborts settlement. An interrupted wave discards the output and keeps the staged input and charge according to [recovery](recovery.md). The job can be executed again only through another authorized action or explicit operator reproduction. A nonzero exit, signal, truncation or timeout is an outcome recorded with the script, exact inputs, hashes, seed, version information and bounded stdout and stderr. Binary output is hex encoded. A successful tool receipt means an execution record is available. Only the termination field reports process success. Neither one verifies the script's conclusion.

The scope is synthetic mathematical research by a trusted operator on Ubuntu 24.04 amd64. This shares the host kernel. It is not hardened tenant isolation. Read-only runtime code remains readable. Host timing, randomness and kernel behavior are outside snapshot restoration. Installation identity records interpreter and bootstrap digests and package versions, not a bitwise image of every library. Use an additional VM boundary and independent review before hostile workloads. Never expose production inputs.

## Reproduction

Ubuntu package versions exercised include python3.12 3.12.3-1ubuntu0.18, python3-numpy 1:1.26.4+ds-6ubuntu1, python3-sympy 1.12-7, python3-mpmath 1.2.1-3, libblas3 and liblapack3 3.12.0-3build1.1, libseccomp2 2.5.5-1ubuntu3.1, bubblewrap 0.9.0-1ubuntu0.3 and util-linux 2.39.3-9ubuntu6.7. The build embeds packages/science/kernel.py. Rebuild Rust after a bootstrap change.

```sh
cargo test --locked computation
"$BIN" --db "$RUN" inspect artifacts
"$BIN" --db "$RUN" reproduce "$ARTIFACT_ID"
```

Reproduction re-executes a recorded job in the same sandbox and reports separate environment and output matches without writing history. Do not conclude a run is reproducible from equal script digests alone.
