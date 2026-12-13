// A worker can spend one grant. All durable effects go through the broker.
import { createInterface } from "node:readline";
import { isDeepStrictEqual } from "node:util";
import {
  createAgentSession,
  DefaultResourceLoader,
  type FileEntry,
  ModelRuntime,
  SessionManager,
  SettingsManager,
  type ToolDefinition,
} from "@earendil-works/pi-coding-agent";
import { arr, int, obj, opt, type Schema, str } from "@earendil-works/pi-schema";

interface Grant {
  entries: FileEntry[];
  tools: string[];
  model: { id: string; input: number; output: number; temperature: number;
    llama?: { inkling?: boolean; effort: string; seed: number; thinking_tokens: number; preserve_thinking: boolean; disable_cache?: boolean;
      top_p: number; top_k: number; presence_penalty: number }
  };
  instruction: string;
  prompt: string;
  injections: string[];
  compact?: { summary: string; tokens: number };
  projection?: { history: string; start: number; past: string[][]; clarified: boolean; stable_system?: boolean; blind_model?: boolean; operation_enum?: boolean };
}
const lines = createInterface({ input: process.stdin, terminal: false })[Symbol.asyncIterator]();
async function receive() {
  const { value, done } = await lines.next();
  if (done) throw Error("broker disconnected");
  return JSON.parse(value);
}
function emit(data: object) {
  return new Promise<void>((resolve, reject) =>
    process.stdout.write(JSON.stringify(data) + "\n", (e) => (e ? reject(e) : resolve())),
  );
}
const text = str({ minLength: 1, maxLength: 2048 });
const id = str({ minLength: 1, maxLength: 128 });
const unsigned = int({ minimum: 0, maximum: 1_000_000_000 });
const coeff = arr(int({ minimum: 0, maximum: 100 }), { minItems: 3, maxItems: 3 });
const specs: Record<string, [string, Schema]> = {
  journal: [
    "Record an objective, hypothesis, revision, investigation, question, abandoned, observation, or note. Use ref for revisions.",
    obj({ kind: id, text, ref: opt(id) }),
  ],
  trajectory: [
    "Run a fresh hidden-wheel trajectory. word is 1..64 characters from T,A,B. Returns the reset bit followed by one sensor bit per operation.",
    obj({ word: str({ minLength: 1, maxLength: 64 }) }),
  ],
  discover: [
    "Submit a partial transition table. operation A or B. kind map asserts targets, exclude rules them out. Provide eight targets in state order 0..7. Use -1 for unknown. Cite trajectory artifact IDs in evidence.",
    obj({ operation:id, kind:id, targets:arr(int({minimum:-1,maximum:7}),{minItems:8,maxItems:8}),evidence:arr(id,{minItems:1,maxItems:24}) }),
  ],
  manage: [
    "For formal managers only. Set a direct report's one-grant priority (action priority, integer 0..3), or recommend continue, terminate, collaborate or review. Recommendations never cancel or authorize spending.",
    obj({ action: id, target: id, priority: opt(unsigned), reason: text }),
  ],
  relate: [
    "Voluntary actions only. Advertise interests, propose collaboration, recommend a coordinator or request_review by action advertise, propose, recommend or request_review with target and reason. To accept or decline use the exposed mail ID as proposal. Use form to create a circle, propose with circle to invite, leave with circle to depart. No authority changes.",
    obj({ action: id, reason: text, target: opt(id), circle: opt(id), proposal: opt(id), refs: opt(arr(id)) }),
  ],
  allowance: [
    "Recommend a larger completion maximum for your next turn only, subject to policy and available funds. This is not a grant.",
    obj({tokens:unsigned,reason:text}),
  ],
  compute: [
    "Run synthetic Python 3.12 with np (NumPy), sp (SymPy), math, statistics, random and a seed. Optional authorized artifact IDs map to contents in inputs. Print results. 2 CPU seconds, 512 MiB, 4096 bytes per stream. Next receipt gives the recorded status and artifact.",
    obj({ script: str({ minLength: 1, maxLength: 4096 }), artifacts: opt(arr(id, {maxItems: 4})), seed: opt(unsigned) }),
  ],
  probe: [
    "Measure the device at x and y in 0..100. The receipt contains a durable artifact.",
    obj({ x: unsigned, y: unsigned }),
  ],
  claim: [
    "Propose three coefficients in objective order. Cite your experimental artifact ids.",
    obj({ coeff, evidence: arr(id), text }),
  ],
  review: [
    "Reproduce a claim from a message using its claim id and coefficients. Supply a verdict and explanation.",
    obj({ claim: id, coeff, text }),
  ],
  send: [
    "Publish an observation, hypothesis, negative, contradiction, request, experiment or validation. Target agent, group, all or exchange. Mode steer, deferred or passive. Unique key per logical submission.",
    obj({ key: id, to: id, kind: id, text, mode: opt(id), priority: opt(unsigned), refs: opt(arr(id)) }),
  ],
  allocate: [
    "Request a token transfer from your discretionary funds to a direct report, or from your group pool to a local researcher.",
    obj({ target: id, amount: unsigned, pool: opt(id), from: opt(id) }),
  ],
  direct: [
    "Set a new assigned objective for a direct report. Does not change its funds.",
    obj({ target: id, text }),
  ],
  remember: ["Store a personal, group or institution memory.", obj({ scope: id, text })],
  recall: [
    "Search accessible memory by substring, optionally by scope.",
    obj({ query: str(), scope: opt(id) }),
  ],
  archive: ["Save an immutable artifact in your private workspace.", obj({ name: id, text })],
  retrieve: ["Retrieve referenced artifact by id.", obj({ id })],
  attend: [
    "Act on a mailbox id. Choose examine, defer, store, clarify, forward (with target), or ignore.",
    obj({ id, action: id, target: opt(id) }),
  ],
  search: ["Select matching exchange publications by substring.", obj({ query: str() })],
  rest: [
    "Suspend your own work for a bounded number of rounds. This does not complete an objective.",
    obj({ rounds: unsigned }),
  ],
};
// The context hook adds current exposures without modifying the Pi entry tree.
// Replay earlier ones at the corresponding state, before that turn's assistant.
// A recent-history treatment trims complete turns on the wire only.
function restoreExposures(job: Grant, body: Record<string, unknown>) {
  const p = job.projection;
  if (!p) return;
  let history = body.messages as { role: string; content: unknown }[];
  const positions = history.flatMap((m, i) =>
    m.role === "user" && Array.isArray(m.content) ? [i] : [],
  );
  if (p.history === "M1" || p.history === "M2") {
    const first = positions[p.start];
    if (first === undefined || positions.length !== p.start + p.past.length + 1)
      throw Error("invalid recent window");
    history = [history[0], ...history.slice(first)];
  }
  let turn = 0;
  // Pi may also project an extractive summary as a user message. Count only the
  // research state messages, in exact order, using the final N+1 user arrays.
  const expanded = history.filter(m => m.role === "user" && Array.isArray(m.content));
  const extra = expanded.length - p.past.length - 1;
  if (extra < 0) throw Error("short Pi history");
  // openai-completions filters assistant messages without visible text
  // or calls. Qwen can stop with only reasoning_content. Preserve that exact
  // field in place without inventing visible text or replaying a tool.
  const assistants = job.entries.flatMap(e =>
    e.type === "message" && e.message.role === "assistant" ? [e.message] : [],
  ).slice(p.start);
  if (assistants.length !== p.past.length) throw Error("unexpected Pi turn count");
  body.messages = history.flatMap((m, index) => {
    if (m.role !== "user" || !Array.isArray(m.content)) return [m];
    const i = turn++ - extra;
    const messages: Array<{role: string; content: unknown; reasoning_content?: string}> =
      [m, ...(p.past[i] ?? []).map(content => ({ role: "user", content }))];
    const prior = assistants[i];
    if (prior && history[index + 1]?.role !== "assistant") {
      const blocks = prior.content;
      if (prior.stopReason !== "stop" || !blocks.length ||
          !blocks.every(b => b.type === "thinking" && b.thinkingSignature === "reasoning_content"))
        throw Error("unexplained assistant omission");
      const reasoning = blocks.flatMap(b => b.type === "thinking" ? [b.thinking] : []).join("\n");
      if (!reasoning.trim()) throw Error("empty assistant entry");
      messages.push({ role: "assistant", content: "", reasoning_content: reasoning });
    }
    return messages;
  });
}

const moduleReady = performance.now();
async function main(job: Grant) {
  let restored = 0;
  let restoreMs = 0;
  const cwd = process.cwd();
  const dir = "/tmp/pi";
  const runtime = await ModelRuntime.create({
    authPath: dir + "/auth.json",
    modelsPath: dir + "/models.json",
  });
  const { input, output, temperature } = job.model;
  // Pi puts its model name in the system prompt. Keep the checkpoint on the
  // broker wire while all subjects see the same neutral provider label.
  const modelId = job.projection?.blind_model ? "collegium-subject" : job.model.id;
  const baseUrl = "http://broker.invalid/v1";
  runtime.registerProvider("collegium", {
    baseUrl,
    api: "openai-completions",
    apiKey: "fixture",
    models: [
      {
        id: modelId,
        name: modelId,
        reasoning: false,
        input: ["text"],
        cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 },
        contextWindow: input + output,
        maxTokens: output,
      },
    ],
  });
  const model = runtime.getModel("collegium", modelId);
  if (!model) throw Error("model missing");
  let hookBody: unknown;
  let requests = 0;
  // Observe the serialized OpenAI request. There is no network fallback. Reject
  // missing hooks and extra provider retries even when Pi swallows a hook error.
  globalThis.fetch = async (url, init) => {
    if (
      ++requests !== 1 ||
      String(url) !== baseUrl + "/chat/completions" ||
      init?.method !== "POST" ||
      typeof init.body !== "string" ||
      !hookBody ||
      !isDeepStrictEqual(JSON.parse(init.body), hookBody)
    ) {
      throw Error("ungranted request or hooks did not match transport");
    }
    await emit({ kind: "request", body: init.body, timings: {
      module_ms: moduleReady, prepare_ms: performance.now() - moduleReady,
      entries: restored, restore_ms: restoreMs,
    } });
    const reply = await receive();
    if (typeof reply.sse !== "string") throw Error("broker refused inference");
    return new Response(reply.sse, { status: 200, headers: { "Content-Type": "text/event-stream" } });
  };
  // The broker buffers the entire response before our local fetch resolves.
  // Keep the SDK timer within the same finite deadline as the Rust owner.
  const arg = process.argv[2];
  const timeoutMs = arg === undefined ? undefined
    : Number(/^--provider-timeout-ms=(\d+)$/.exec(arg)?.[1]);
  if (timeoutMs !== undefined &&
      (!Number.isSafeInteger(timeoutMs) || timeoutMs < 10 || timeoutMs > 3_600_000))
    throw Error("invalid provider timeout");
  const settingsManager = SettingsManager.inMemory({
    retry: { enabled: false, provider: { maxRetries: 0, timeoutMs } },
    compaction: { enabled: false },
    cacheWarming: "off",
  });
  const resourceLoader = new DefaultResourceLoader({
    cwd,
    agentDir: dir,
    noExtensions: true,
    noSkills: true,
    noContextFiles: true,
    noPromptTemplates: true,
    noThemes: true,
    settingsManager,
    systemPrompt: job.instruction,
    extensionFactories: [
      (pi) => {
        pi.on("context", (event) => ({
          messages: [
            ...event.messages,
            ...job.injections.map((content) => ({
              role: "user" as const,
              content,
              timestamp: 0,
            })),
          ],
        }));
        pi.on("before_provider_request", (event) => {
          const body = {
            ...(event.payload as Record<string, unknown>),
            max_tokens: output,
            temperature,
          } as Record<string, unknown>;
          if (job.projection?.blind_model) body.model = job.model.id;
          delete body.max_completion_tokens;
          restoreExposures(job, body);
          // Keep the generic SDK reasoning mapper off. Pin this serving template
          // explicitly and require the Rust grant to match every option.
          const q = job.model.llama;
          if (q) {
            Object.assign(body, {
              stream_options: { include_usage: true },
              chat_template_kwargs: q.inkling ? { reasoning_effort: q.effort } : {
                enable_thinking: q.effort !== "off",
                reasoning_effort: q.effort,
                preserve_thinking: q.preserve_thinking,
              },
              ...(q.inkling ? {} : { reasoning_budget_tokens: q.thinking_tokens }),
              seed: q.seed, top_p: q.top_p, top_k: q.top_k, min_p: 0,
              presence_penalty: q.presence_penalty, repeat_penalty: 1,
              cache_prompt: !q.disable_cache,
            });
            delete body.reasoning_effort;
          }
          hookBody = JSON.parse(JSON.stringify(body));
          return body;
        });
      },
    ],
  });
  await resourceLoader.reload();
  const restoreStart = performance.now();
  if (job.projection?.stable_system) {
    // Pi renders Object.values(sections) in insertion order. The durable JSON
    // map sorts keys. Restore the original three sections of this pinned SDK.
    for (const entry of job.entries) {
      const msg = entry.type === "compaction" ? entry.systemMessage
          : entry.type === "message" ? entry.message : undefined;
      if (msg?.role !== "system") continue;
      const s = msg.sections;
      if (!s) continue;
      if (Object.keys(s).sort().join(",") !== "cwd,model,preamble")
        throw Error("unexpected system sections");
      msg.sections = { preamble: s.preamble, model: s.model, cwd: s.cwd };
    }
  }
  const manager = SessionManager.inMemory(cwd, undefined, job.entries.length ? job.entries : undefined);
  if (job.compact) manager.appendCompaction(job.compact.summary, null, job.compact.tokens);
  const intents: object[] = [];
  const customTools: ToolDefinition[] = job.tools.map((name) => {
    let [description, parameters] = specs[name];
    if (job.projection?.clarified && name === "discover") {
      description = "File a complete or partial finding. Journal entries stay private. For A or B, kind map asserts targets and exclude rules them out. Provide 8 entries in source order 0..7 with -1 for unknown. In evidence give only trajectory artifact IDs from receipts, including calibration and support. Optional methods accepts a successful computation ID only if its artifacts parameter named at least one trajectory and every input ID appears in evidence. Omit methods for scripts using copied values. A receipt confirms filing only.";
      parameters = obj({
        operation: job.projection.operation_enum ? { ...id, enum: ["A", "B"] } : id, kind: id,
        targets: arr(int({minimum:-1,maximum:7}),{minItems:8,maxItems:8}),
        evidence: arr(id,{minItems:1,maxItems:24}),
        methods: opt(arr(id,{maxItems:4})),
      });
    }
    return {
      name,
      label: name,
      description,
      parameters,
      executionMode: "sequential",
      execute: async (call, args) => {
        const intent = { call, name, args };
        intents.push(intent);
        await emit({ kind: "tool", intent });
        return {
          content: [{ type: "text", text: "Staged for policy review. Check the next receipt." }],
          details: {},
          terminate: true,
        };
      },
    };
  });
  const { session } = await createAgentSession({
    cwd,
    agentDir: dir,
    model,
    modelRuntime: runtime,
    resourceLoader,
    sessionManager: manager,
    settingsManager,
    tools: job.tools,
    customTools,
    thinkingLevel: "off",
  });
  try {
    if (!isDeepStrictEqual(session.getActiveToolNames().sort(), [...job.tools].sort()))
      throw Error("tool drift");
    restored = job.entries.length;
    restoreMs = performance.now() - restoreStart;
    await session.prompt(job.prompt);
    const last = session.messages.findLast((m) => m.role === "assistant");
    if (!last || requests !== 1 || !["stop", "toolUse"].includes(last.stopReason)) {
      throw Error("Pi turn failed: " + (last?.errorMessage ?? last?.stopReason ?? "no assistant"));
    }
    const calls = last.content.filter(c => c.type === "toolCall");
    if (calls.length !== intents.length || new Set(calls.map(c => c.id)).size !== calls.length ||
        calls.some(c => !c.id || !c.name)) throw Error("incomplete or duplicate tool batch");
    await emit({
      kind: "complete",
      entries: [manager.getHeader(), ...manager.getEntries()],
      count: intents.length,
      usage: last.usage,
      stop: last.stopReason,
      text: session.getLastAssistantText() ?? "",
      session: manager.getSessionId(),
      leaf: manager.getLeafId(),
      node: process.version,
    });
  } finally {
    session.dispose();
  }
}
try {
  if (process.argv[2] === "--doctor") {
    const [major, minor] = process.versions.node.split(".").map(Number);
    if (major < 22 || (major === 22 && minor < 19)) throw Error("Node 22.19+ required");
    const manager = SessionManager.inMemory();
    await emit({
      node: process.version,
      tools: Object.keys(specs).sort(),
      cwd: process.cwd(),
      session: !!manager.getSessionId(),
      offline: process.env.PI_OFFLINE === "1",
    });
  } else {
    await main(await receive());
  }
  process.exit(0);
} catch (error) {
  await emit({ kind: "failure", message: String(error).slice(0, 1024) });
  process.exit(1);
}
