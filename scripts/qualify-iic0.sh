#!/usr/bin/env bash
# Offline only. Run in a fresh checkout. No campaign ledger or transport.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
out=${1:-runs/acceptance-iic0}
mkdir -p "$(dirname "$out")"
mkdir "$out"
unset COLLEGIUM_SOCKET COLLEGIUM_SOCKET_1 COLLEGIUM_SOCKET_2 COLLEGIUM_SOCKET_3
unset LANGFUSE_PUBLIC_KEY LANGFUSE_SECRET_KEY LANGFUSE_HOST LANGFUSE_BASE_URL
export COLLEGIUM_ROOT="$PWD" CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-6}
scripts/qualify-iib.sh "$out/earlier"
target=$(cargo metadata --no-deps --format-version 1 | python3 -c 'import json,sys;print(json.load(sys.stdin)["target_directory"])')
export COLLEGIUM_BIN="$target/release/collegium"
python3 experiments/iic0/lookup.py > "$out/lookup.json"
python3 experiments/iic0/treatments.py > "$out/treatments.json"
PYTHONPATH=experiments/iic0 python3 - "$out" <<'PY'
import json
import sys
from pathlib import Path
from controls import ROOT, cli, digest, PROFILES, require, save
import difficulty, expansion, extended
out=Path(sys.argv[1])
prior=out/'earlier'
summary=json.loads((prior/'baseline/regression.json').read_text())
for key,path in [('organizations','organizations/summary.json'),('stress','stress/summary.json')]:
    summary[key]=len(json.loads((prior/path).read_text()))
require((summary["organizations"],summary["stress"])==(13,14),"missing dynamics controls")
require(PROFILES["mac"]["launcher_sha256"]==digest((ROOT/"deploy/mac/serve.sh").read_bytes()),"changed server launcher")
require(PROFILES["rtx"]["shards"]==PROFILES["deep"]["shards"]==PROFILES["mac"]["shards"],"changed weights")
definitions=json.loads((out/'treatments.json').read_text())
definitions.update(expansion.definitions())
definitions.update(difficulty.definitions())
for mode in ("c1","c2","s1","s2-32","s2-64"):
    definitions[mode]=extended.build(mode)
for name,c in definitions.items():
    file=out/(name+'.json')
    db=out/(name+'.sqlite')
    save(file,c)
    cli(db,'create',file)
    cli(db,'verify')
    if name in ("field","w660041-low","c1","c2","s1","s2-32","s2-64","d-three-procedure"):
        requests=cli(db,'preview')
        require(len(requests)==len(c["population"]),"missing preview")
        for first in requests:
            body=json.loads(first["body"])
            require(not body["cache_prompt"] and body["max_tokens"]==4096,"wrong first grant")
            require(str(c["seed"]) not in first["body"],"world seed leaked to subject")
summary["validated_definitions"]=len(definitions)
save(out/"regression.json",summary)
print(json.dumps(summary,sort_keys=True))
PY
# Analyst controls. Reuse pinned packages if available. Otherwise install only
# into this fresh acceptance directory, never into a Pi or computation worker.
if ! python3 -c 'from importlib.metadata import version; assert version("python-sat")=="1.9.dev27" and version("six")=="1.17.0"' 2>/dev/null; then
    python3 -m pip install --no-deps --only-binary=:all: --target "$out/analyst" -r experiments/iic0/assessment-requirements.txt
    export PYTHONPATH="$(realpath "$out/analyst")${PYTHONPATH:+:$PYTHONPATH}"
fi
python3 experiments/iic0/check_paths.py -v 2>&1 | tee "$out/path-checks.log"
