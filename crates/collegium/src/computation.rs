//! Execute synthetic math jobs in a fresh, read-only, networkless namespace.
//! The Python bootstrap never receives an institutional path or authority.
use crate::{
    communication::can_read,
    memory::archive,
    state::{Ticket, World},
    store::{Log, hash},
};
use eyre::WrapErr;
use eyre::{Result, ensure, eyre};
use serde_json::{Value, json};
use std::{
    io::{Read, Write},
    path::Path,
    process::{Command, Stdio},
    thread,
    time::{Duration, Instant},
};

#[derive(Debug)]
pub struct BoundaryFault;
impl std::fmt::Display for BoundaryFault {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "scientific sandbox failed")
    }
}

const KERNEL: &str = include_str!("../../../packages/science/kernel.py");
const MAX_BYTES: usize = 4096;
const WALL_MS: u64 = 5000;
const CPU: u64 = 2;
const MEMORY: u64 = 512 * 1024 * 1024;
const PYTHON: &str = "/usr/bin/python3.12";
const LIBS: &[&str] = &[
    "ld-linux-x86-64.so.2",
    "libc.so.6",
    "libm.so.6",
    "libz.so.1",
    "libexpat.so.1",
    "libffi.so.8",
    "libseccomp.so.2",
    "libblas.so.3",
    "liblapack.so.3",
    "libquadmath.so.0",
    "libgfortran.so.5",
    "libgcc_s.so.1",
    "libstdc++.so.6",
    "libbz2.so.1.0",
    "liblzma.so.5",
    "libcrypto.so.3",
];

fn sandbox() -> Result<Command> {
    let mut cmd = Command::new("/usr/bin/prlimit");
    cmd.env_clear()
        .args([
            format!("--as={MEMORY}:{MEMORY}"),
            format!("--cpu={CPU}:{CPU}"),
        ])
        .args([
            "--core=0:0",
            "--fsize=0:0",
            "--nofile=96:96",
            "--",
            "/usr/bin/bwrap",
            "--unshare-all",
            "--unshare-user",
            "--disable-userns",
            "--new-session",
            "--die-with-parent",
            "--cap-drop",
            "ALL",
            "--clearenv",
            "--setenv",
            "OPENBLAS_NUM_THREADS",
            "1",
            "--setenv",
            "OMP_NUM_THREADS",
            "1",
            "--setenv",
            "LC_ALL",
            "C.UTF-8",
            "--ro-bind",
            PYTHON,
            PYTHON,
            "--ro-bind",
            "/usr/lib/python3.12",
            "/usr/lib/python3.12",
            "--symlink",
            "lib/x86_64-linux-gnu",
            "/lib64",
        ]);
    for name in LIBS {
        let file = format!("/lib/x86_64-linux-gnu/{name}");
        cmd.arg("--ro-bind")
            .arg(Path::new(&file).canonicalize()?)
            .arg(file);
    }
    for name in ["numpy", "sympy", "mpmath"] {
        cmd.arg("--ro-bind")
            .arg(format!("/usr/lib/python3/dist-packages/{name}"))
            .arg(format!("/opt/math/{name}"));
    }
    cmd.args([
        "--dir",
        "/work",
        "--chdir",
        "/work",
        "--remount-ro",
        "/",
        "--",
        PYTHON,
        "-I",
        "-S",
        "-B",
        "-u",
        "-c",
        KERNEL,
    ])
    .stdin(Stdio::piped())
    .stdout(Stdio::piped())
    .stderr(Stdio::piped());
    Ok(cmd)
}

fn drain(mut reader: impl Read, limit: usize) -> std::io::Result<Vec<u8>> {
    let mut bytes = Vec::new();
    reader
        .by_ref()
        .take((limit + 1) as u64)
        .read_to_end(&mut bytes)?;
    Ok(bytes)
}

fn output(bytes: &[u8]) -> Value {
    match std::str::from_utf8(bytes) {
        Ok(text) => json!({"text":text}),
        Err(_) => json!({"hex":hex::encode(bytes)}),
    }
}

fn run(job: &Value) -> Result<Value> {
    let input = serde_json::to_vec(job)?;
    ensure!(
        input.len() <= 16_384,
        "combined experiment input exceeds 16 KiB"
    );
    let mut cmd = sandbox()?;
    let start = Instant::now();
    let mut child = cmd.spawn()?;
    let mut writer = child.stdin.take().unwrap();
    let stdout = child.stdout.take().unwrap();
    let stderr = child.stderr.take().unwrap();
    let mut timed_out = false;
    let (status, out, err) = thread::scope(|s| -> Result<_> {
        let write = s.spawn(move || writer.write_all(&input));
        let stdout = s.spawn(move || drain(stdout, MAX_BYTES + 256));
        let stderr = s.spawn(move || drain(stderr, MAX_BYTES));
        let status = loop {
            if let Some(status) = child.try_wait()? {
                break status;
            }
            if start.elapsed() >= Duration::from_millis(WALL_MS) {
                timed_out = true;
                let _ = child.kill();
                break child.wait()?;
            }
            thread::sleep(Duration::from_millis(5));
        };
        let data = stdout.join().unwrap()?;
        let errors = stderr.join().unwrap()?;
        let _ = write.join().unwrap();
        Ok((status, data, errors))
    })?;
    let Some(pos) = out.iter().position(|b| *b == b'\n').filter(|i| *i < 256) else {
        return Err(eyre!(
            "scientific sandbox unavailable: {}",
            String::from_utf8_lossy(&err)
        ));
    };
    let env: Value = serde_json::from_slice(&out[..pos])?;
    ensure!(env["seccomp"] == true, "missing kernel admission");
    let out = &out[pos + 1..];
    let exceeded = out.len() > MAX_BYTES || err.len() > MAX_BYTES;
    let stdout = output(&out[..out.len().min(MAX_BYTES)]);
    let stderr = output(&err[..err.len().min(MAX_BYTES)]);
    use std::os::unix::process::ExitStatusExt;
    let termination = if timed_out {
        "timeout"
    } else if exceeded {
        "output_limit"
    } else if status.success() {
        "exited"
    } else {
        "failed"
    };
    Ok(
        json!({"job":job,"input_sha256":hash(serde_json::to_vec(job)?),"environment":env,
        "kernel_sha256":hash(KERNEL),"python_sha256":hash(std::fs::read(PYTHON)?),
        "policy":"math-linux-amd64-v1","limits":{"wall_ms":WALL_MS,"cpu_s":CPU,"as_bytes":MEMORY,"bytes_per_stream":MAX_BYTES},
        "termination":termination,"exit_code":status.code(),"signal":status.signal(),"truncated":exceeded,
        "elapsed_ms":start.elapsed().as_millis() as u64,"stdout":stdout,"stderr":stderr}),
    )
}
pub fn prepare(w: &World, t: &Ticket, args: &Value) -> Result<Value> {
    let script = args["script"]
        .as_str()
        .ok_or_else(|| eyre!("missing script"))?;
    ensure!(
        !script.is_empty() && script.len() <= MAX_BYTES,
        "invalid script size"
    );
    let seed = args["seed"].as_u64().unwrap_or(0);
    ensure!(seed <= u32::MAX as u64, "seed outside range");
    let mut inputs = serde_json::Map::new();
    if let Some(refs) = args["artifacts"].as_array() {
        ensure!(refs.len() <= 4, "too many inputs");
        for id in refs {
            let key = id.as_str().ok_or_else(|| eyre!("invalid input"))?;
            ensure!(
                can_read(w, &t.actor, key) && w.artifacts.contains_key(key),
                "unauthorized input"
            );
            inputs.insert(key.to_string(), w.artifacts[key]["content"].clone());
        }
    }
    let job = json!({"script":script,"inputs":inputs,"seed":seed});
    ensure!(
        serde_json::to_vec(&job)?.len() <= 16_384,
        "combined experiment input exceeds 16 KiB"
    );
    run(&job).wrap_err(BoundaryFault)
}
pub fn compute(w: &mut World, t: &Ticket, args: &Value, log: &mut Log) -> Result<Value> {
    let result = prepare(w, t, args)?;
    commit(w, t, result, log)
}
pub fn commit(w: &mut World, t: &Ticket, result: Value, log: &mut Log) -> Result<Value> {
    let key = archive(w, t, "computation", result.clone(), log)?;
    let receipt = json!({"artifact":key,"input_sha256":result["input_sha256"],
        "termination":result["termination"],"exit_code":result["exit_code"],"truncated":result["truncated"],
        "stdout":result["stdout"],"stderr":result["stderr"]});
    log.record(&t.actor, "experiment.computed", &t.id, receipt.clone());
    Ok(receipt)
}

pub fn reproduce(w: &World, key: &str) -> Result<Value> {
    let item = w
        .artifacts
        .get(key)
        .ok_or_else(|| eyre!("artifact unavailable"))?;
    let original = &item["content"];
    ensure!(
        item["name"] == "computation"
            && original.is_object()
            && item["hash"] == hash(serde_json::to_vec(original)?)
            && original["input_sha256"] == hash(serde_json::to_vec(&original["job"])?),
        "expected a recorded computation"
    );
    let result = run(&original["job"])?;
    let environment = [
        "kernel_sha256",
        "policy",
        "environment",
        "python_sha256",
        "limits",
    ]
    .iter()
    .all(|k| result[k] == original[k]);
    let equal = [
        "stdout",
        "stderr",
        "termination",
        "truncated",
        "exit_code",
        "signal",
    ]
    .iter()
    .all(|k| result[k] == original[k]);
    Ok(
        json!({"artifact":key,"environment_matched":environment,"outputs_matched":equal,"result":result}),
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    fn execute(script: &str) -> Value {
        run(&json!({"script":script,"inputs":{"x":[1,2,3]},"seed":151})).unwrap()
    }
    #[test]
    fn scientific_kernel() {
        let r = execute("print(np.sum(inputs['x']),sp.factorial(5),statistics.mean(inputs['x']))");
        assert_eq!(r["stdout"]["text"], "6 120 2\n", "{r}");
        assert_eq!(r["termination"], "exited");
    }

    #[test]
    fn deny_host_files_ambient_secrets_network_processes_and_writes() {
        let result = execute(
            r#"import socket, os, pathlib
assert not any(pathlib.Path(p).exists() for p in ['/etc/passwd','/proc','/home','/bin/sh','/.env','/app','/tmp'])
assert not any('KEY' in k or 'TOKEN' in k or 'LANGFUSE' in k for k in os.environ)
for attempt in [socket.socket,os.fork,lambda:open('/work/out','w'),lambda:os.system('true')]:
    try:
        r=attempt()
        assert r==-1 or r==32512
    except OSError:
        pass
print('isolated')"#,
        );
        assert_eq!(result["stdout"]["text"], "isolated\n", "{result}");
    }

    #[test]
    fn enforce_cpu_and_output_caps() {
        let r = execute("print('x'*200000)");
        assert_eq!(r["termination"], "output_limit", "{r}");
        assert_eq!(r["stdout"]["text"].as_str().unwrap().len(), 4096);
        let r = execute("while True: pass");
        assert_eq!(r["termination"], "failed", "{r}");
        assert!(r["elapsed_ms"].as_u64().unwrap() <= WALL_MS);
    }
    #[test]
    fn enforce_memory_and_wall() {
        let r = execute("print(len(bytearray(1024**3)))");
        assert_eq!(r["termination"], "failed");
        assert!(
            r["stderr"]["text"]
                .as_str()
                .unwrap()
                .contains("MemoryError")
        );
        let r = execute("import time; time.sleep(30)");
        assert_eq!(r["termination"], "timeout");
        assert!(r["elapsed_ms"].as_u64().unwrap() < WALL_MS + 2000);
    }
}
