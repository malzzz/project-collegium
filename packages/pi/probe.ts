// M0. Local, deterministic and deliberately independent of the production adapter.
import assert from "node:assert/strict";
import { createServer } from "node:http";
import { mkdtempSync, rmSync, mkdirSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { spawn, spawnSync } from "node:child_process";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";
import { once } from "node:events";
import { BACKGROUND_CONTEXT as ctx } from "@earendil-works/chord/context";
import { createModels } from "@earendil-works/pi-ai/models";
import { fauxAssistantMessage, fauxProvider } from "@earendil-works/pi-ai/providers/faux";
import {
  createRegistry,
  defineExtension,
  GenerationTask,
  Harness,
  hook,
} from "@earendil-works/pi-durable";
import { openNodeSqliteStorage } from "@earendil-works/pi-durable/storage/sqlite/node";
import {
  createAgentSession,
  DefaultResourceLoader,
  ModelRuntime,
  SessionManager,
  SettingsManager,
} from "@earendil-works/pi-coding-agent";
import { obj, num } from "@earendil-works/pi-schema";

const self = fileURLToPath(import.meta.url);
const timeout = setTimeout(() => {
  console.error("probe timed out");
  process.exit(2);
}, 30000);
async function durable(path: string, crash: boolean) {
  const faux = fauxProvider();
  const models = createModels();
  models.setProvider(faux.provider);
  let providerCalls = 0,
    requestHooks = 0;
  faux.setResponses([
    () => {
      providerCalls++;
      if (crash) process.exit(42);
      return fauxAssistantMessage("after restart");
    },
  ]);
  const registry = createRegistry();
  registry.install(
    defineExtension({
      name: "observe",
      hooks: [
        hook(GenerationTask, {
          beforeRequest: ({ messages }) => {
            requestHooks++;
            return { messages };
          },
        }),
      ],
    }),
  );
  const harness = await Harness.open(
    await openNodeSqliteStorage(path),
    {
      registry,
      models,
      settings: { retry: { baseDelayMs: 5 } },
    },
    ctx,
  );
  try {
    const root = await harness.root(ctx, { agent: { model: { provider: "faux", modelId: "faux-1" } } });
    const submit = () => root.submit({ type: "input", content: "question", requestId: "same" }, ctx);
    const result = await (await submit()).wait(ctx);
    assert.equal(result.status, "done");
    if (result.status !== "done" || result.type !== "input") throw Error("unexpected submission");
    const fork = await root.fork(result.answer, { ownership: { kind: "ownerless" } }, ctx);
    assert.notEqual(root.id, fork.id);
    assert.deepEqual(await (await submit()).wait(ctx), result);
    assert.equal(providerCalls, 1);
    console.log(
      JSON.stringify({
        durable: "sqlite",
        midRequestExit: 42,
        recovered: result.status,
        duplicateReused: true,
        fork: true,
        requestHooksOnReopen: requestHooks,
        providerCallsOnReopen: providerCalls,
      }),
    );
  } finally {
    await harness.close(ctx);
  }
}
if (process.argv[2] === "crash") {
  await durable(process.argv[3], true);
  process.exit(3);
}
const dir = mkdtempSync(join(tmpdir(), "collegium-probe-"));
const env = {
  HOME: dir,
  PI_CODING_AGENT_DIR: dir,
  PATH: process.env.PATH,
  PI_OFFLINE: "1",
  PI_SKIP_VERSION_CHECK: "1",
};
const requests: Record<string, unknown>[] = [];
let steering: (() => Promise<void>) | undefined;
const server = createServer(async (req, res) => {
  const chunks: Buffer[] = [];
  for await (const chunk of req) chunks.push(chunk);
  requests.push(JSON.parse(Buffer.concat(chunks).toString()));
  if (steering) {
    const steer = steering;
    steering = undefined;
    await steer();
  }
  const tool = requests.length === 1;
  res.writeHead(200, { "content-type": "text/event-stream" });
  for (const [delta, finish_reason] of [
    [
      {
        role: "assistant",
        ...(tool
          ? {
              tool_calls: [
                {
                  index: 0,
                  id: "probe-1",
                  type: "function",
                  function: { name: "measure", arguments: '{"x":7}' },
                },
              ],
            }
          : { content: "ok" }),
      },
      null,
    ],
    [{}, tool ? "tool_calls" : "stop"],
  ])
    res.write(
      "data: " +
        JSON.stringify({
          id: "local",
          object: "chat.completion.chunk",
          model: "test",
          created: 1,
          choices: [{ index: 0, delta, finish_reason }],
          ...(finish_reason
            ? { usage: { prompt_tokens: 10, completion_tokens: 4, total_tokens: 14 } }
            : {}),
        }) +
        "\n\n",
    );
  res.end("data: [DONE]\n\n");
});
try {
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  const address = server.address();
  assert(address && typeof address === "object");
  const provider = {
    baseUrl: "http://127.0.0.1:" + address.port + "/v1",
    api: "openai-completions" as const,
    apiKey: "fixture",
    models: [
      {
        id: "test",
        name: "test",
        reasoning: false,
        input: ["text" as const],
        cost: { input: 0, output: 0, cacheRead: 0, cacheWrite: 0 },
        contextWindow: 32768,
        maxTokens: 512,
      },
    ],
  };
  const runtime = await ModelRuntime.create({
    authPath: join(dir, "auth.json"),
    modelsPath: join(dir, "models.json"),
  });
  runtime.registerProvider("probe", provider);
  const model = runtime.getModel("probe", "test");
  assert(model);
  let throwHook = false;
  const loader = new DefaultResourceLoader({
    cwd: dir,
    agentDir: dir,
    noContextFiles: true,
    noThemes: true,
    noExtensions: true,
    noPromptTemplates: true,
    noSkills: true,
    systemPrompt: "Only measure.",
    extensionFactories: [
      (pi) => {
        pi.on("context", (e) => ({
          messages: [...e.messages, { role: "user", content: "EPHEMERAL", timestamp: 1 }],
        }));
        pi.on("before_provider_request", (e) => {
          if (throwHook) throw Error("intentional probe");
          return { ...(e.payload as object), temperature: 0.123 };
        });
      },
    ],
  });
  await loader.reload();
  const manager = SessionManager.inMemory(dir);
  const { session } = await createAgentSession({
    cwd: dir,
    agentDir: dir,
    model,
    modelRuntime: runtime,
    resourceLoader: loader,
    sessionManager: manager,
    settingsManager: SettingsManager.inMemory({
      retry: { enabled: false },
      compaction: { enabled: false },
    }),
    tools: ["measure"],
    customTools: [
      {
        name: "measure",
        label: "measure",
        description: "measure",
        parameters: obj({ x: num() }),
        execute: async (_, a) => ({
          content: [{ type: "text", text: "measured " + (a as { x: number }).x }],
          details: {},
          terminate: true,
        }),
      },
    ],
  });
  try {
    await session.prompt("first");
    assert.equal(requests.length, 1);
    assert.match(JSON.stringify(requests[0]), /EPHEMERAL/);
    assert.equal(requests[0].temperature, 0.123);
    assert.doesNotMatch(JSON.stringify(manager.getEntries()), /EPHEMERAL/);
    assert.match(JSON.stringify(manager.getEntries()), /measured 7/);
    const boundary = manager.getLeafId()!;
    steering = async () => {
      await session.steer("INTERRUPT");
      await session.followUp("LATER");
    };
    await session.prompt("second");
    assert.equal(Number(requests.length), 4);
    assert.match(JSON.stringify(requests[2]), /INTERRUPT/);
    assert.doesNotMatch(JSON.stringify(requests[2]), /LATER/);
    assert.match(JSON.stringify(requests[3]), /LATER/);
    const entries = structuredClone([manager.getHeader()!, ...manager.getEntries()]);
    const restored = SessionManager.inMemory(dir, undefined, entries);
    assert.equal(restored.getSessionId(), manager.getSessionId());
    restored.branch(boundary);
    assert.match(JSON.stringify(restored.buildSessionContext()), /measured 7/);
    assert.doesNotMatch(JSON.stringify(restored.buildSessionContext()), /LATER/);
    restored.appendCompaction("SUMMARY", null, 14);
    assert.match(JSON.stringify(restored.buildSessionContext()), /SUMMARY/);
    assert.doesNotMatch(JSON.stringify(restored.buildSessionContext()), /measured 7/);
    throwHook = true;
    await session.prompt("HOOK FAILURE");
    assert.match(JSON.stringify(requests.at(-1)), /HOOK FAILURE/);
    assert.notEqual(requests.at(-1)?.temperature, 0.123);
    console.log(
      JSON.stringify({
        hookThrewYetRequestArrived: true,
        compaction: true,
        sdk: "restored",
        customTool: true,
        requestOnly: true,
        providerOverride: true,
        requests: requests.length,
        steeringBeforeFollowup: true,
        branch: true,
        stats: session.getSessionStats().tokens,
      }),
    );
  } finally {
    session.dispose();
  }
  mkdirSync(join(dir, "rpc"));
  writeFileSync(join(dir, "models.json"), JSON.stringify({ providers: { probe: provider } }));
  const rpc = spawn(
    process.execPath,
    [
      resolve("node_modules/@earendil-works/pi-coding-agent/dist/bundle/cli.js"),
      "--mode",
      "rpc",
      "--no-session",
      "--model",
      "probe/test",
      "--no-tools",
      "-ne",
      "-ns",
      "-nc",
      "--no-themes",
      "--no-prompt-templates",
    ],
    { cwd: join(dir, "rpc"), env, stdio: ["pipe", "pipe", "inherit"] },
  );
  const lines = createInterface({ input: rpc.stdout });
  try {
    const events: string[] = [];
    rpc.stdin.write('{"type":"prompt","id":"p","message":"RPC test"}\n');
    for await (const line of lines) {
      const event = JSON.parse(line);
      if (event.type === "response") assert(event.success, line);
      events.push(event.type);
      if (event.type === "agent_settled") break;
    }
    assert(events.includes("response") && events.includes("agent_settled"));
    assert.match(JSON.stringify(requests.at(-1)), /RPC test/);
    console.log(JSON.stringify({ rpc: "settled", events }));
  } finally {
    rpc.kill("SIGKILL");
    lines.close();
  }
  const path = join(dir, "durable.db");
  const run = spawnSync(process.execPath, [self, "crash", path], { cwd: dir, env, timeout: 10000 });
  assert.equal(run.status, 42, run.stderr.toString());
  await durable(path, false);
} finally {
  clearTimeout(timeout);
  server.close();
  rmSync(dir, { recursive: true, force: true });
}
