# Dedicated Qwen4 deployment

The designated machine is mallory-dev-1. Its existing user manager lingers. The Collegium unit is a **user** unit, started manually and left disabled at boot. It does not depend on the older system inference units. The current operator can inspect or stop this deployment with

```sh
ssh mallory@mallory-dev-1 'systemctl --user status collegium-qwen4 --no-pager'
ssh mallory@mallory-dev-1 'curl -fsS --unix-socket "$XDG_RUNTIME_DIR/collegium-qwen4/server.sock" http://localhost/health'
ssh mallory@mallory-dev-1 'systemctl --user stop collegium-qwen4'
ssh mallory@mallory-dev-1 'systemctl --user start collegium-qwen4'
```

## Reproduction on the authorized machine

Check occupancy with nvidia-smi first. Use CUDA 12.8.93, SM86, driver 580.196.07, GCC/G++ 13.3.0, CUDA host GCC 11.5.0, CMake 3.22.2 and GNU make. The scripts assume the user's existing home and an empty dedicated build prefix. The two downloads are public HTTPS, hash checked against [the manifest](manifest.json). Weights stay in /bulk/shared/models. No model hub credentials needed.

```sh
ssh mallory@mallory-dev-1 'bash -s' < deploy/qwen4/weights.sh
ssh mallory@mallory-dev-1 'bash -s' < deploy/qwen4/build.sh
scp deploy/qwen4/collegium-qwen4.service mallory@mallory-dev-1:collegium-q4/
ssh mallory@mallory-dev-1 '
  set -e
  cd ~/collegium-q4
  systemd-analyze --user verify ./collegium-qwen4.service
  mkdir -p ~/.config/systemd/user
  install -m600 collegium-qwen4.service ~/.config/systemd/user/
  systemctl --user daemon-reload
  systemctl --user start collegium-qwen4
'
```

The [unit](collegium-qwen4.service) pins all layers on CUDA, no speculative decoding, no multimodal projection, four independent slots, no shifting, no web UI, no built-in tools and no remote listener. CPU-mapped buffers include the n-gram table. No automatic warmup. On startup the server can return HTTP 503 while weights load. Treat only a successful health check as readiness. Stop uses SIGINT and a 40 second stop timeout. The server's HTTP timeout and default n-predict are additional bounds. The broker enforces grant maxima, model identity, preflight and a wall deadline. No OS claim is made that other programs run by this same trusted user cannot access a user socket.

For local access, set COLLEGIUM_SOCKET to the same fresh absolute path in both operator terminals and run the following from the repository root.

```sh
umask 077
mkdir -p runs/transport
export COLLEGIUM_SOCKET="$PWD/runs/transport/qwen4.sock"
deploy/qwen4/connect.sh
# In the second terminal with the same export
curl -fsS --unix-socket "$COLLEGIUM_SOCKET" http://localhost/health
```

Close the foreground forward with Ctrl-C. Use a fresh path for another session. The manifest port is only the HTTP authority in the request URI. The client explicitly binds the Unix socket, with no fallback to IP. Neither the forward nor user credentials enter Pi. Model substitution requires a new weight manifest, unit, runtime identity checks and counting controls. A weight hash pins the embedded tokenizer. No claim of token parity with a different reference tokenizer or quantization.

The model alias, reported build abbreviation, rendered template digest, slot count and context are checked on each run. The deployment and binary digests in the manifest are installation evidence. The API cannot attest those files. Recheck them on the designated host after any rebuild.
