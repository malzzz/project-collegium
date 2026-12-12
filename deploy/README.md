# Phase I single-node fixture example

See [the separate Qwen4 runbook](qwen4/README.md) for the running Phase II-A user service.

The Phase I example unit runs a single already-created fixture database and exits on a terminal or suspended boundary. Static verification used systemd-analyze with a temporary copy pointing at the locally compiled release binary. No system service was installed or launched.

For an authorized test deployment, use a dedicated unprivileged account. The unit assumes these local paths.

* /opt/collegium/bin/collegium holds the release binary.
* /opt/collegium contains dist/worker.js, package-lock.json and the corresponding production node_modules. Build with development dependencies first. The worker requires the three declared Pi packages. Keep this tree read-only and free of secrets.
* /opt/collegium/node/bin/node is Node 22.19 or newer. Use the same Node and npm lock as the qualified build when comparing runs.
* /var/lib/collegium is private to the service account. The instance name chooses the existing database, for example demo.sqlite. Create the database and run doctor as that account with the same COLLEGIUM_ROOT and PATH first.
* /usr/bin/bwrap and Linux unprivileged namespaces must work under the service's system policy. Never drop isolation on failure. Validate the unit's limits on the intended workload. Its network denial is for fixtures.

The unit intentionally has no install target, restart loop or automatic setup. For graceful suspension issue the CLI's signal suspend against the same database and wait for the process to exit. A system stop may instead interrupt a reservation. Start again to exercise wave recovery. Keep a coordinated backup via SQLite's backup API or copy a stopped, checkpointed database. Never copy just the main file during active WAL writes.
