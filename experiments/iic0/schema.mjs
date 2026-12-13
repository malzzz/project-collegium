// Offline replay of the SDK's validation boundary. Never execute any tool.
// The projection returns categories, not argument values or validation messages.
import {compile} from "@earendil-works/pi-schema";
import {formats} from "@earendil-works/pi-schema/formats";
import {readFileSync} from "node:fs";
import {isDeepStrictEqual} from "node:util";

const rows = JSON.parse(readFileSync(0, "utf8"));
const cache = new Map();
function check({tools,calls}) {
  const validators = new Map(tools.map(({function: spec}) => {
    const key = JSON.stringify(spec.parameters);
    if (!cache.has(key)) {
      cache.set(key, compile(spec.parameters, {formats,coerce:true,unresolvedRefs:"reject"}));
    }
    return [spec.name, cache.get(key)];
  }));
  return calls.map(({name,args}) => {
    if (!validators.has(name)) return "unknown_name";
    const result = validators.get(name).parse(structuredClone(args));
    if (result.ok) return isDeepStrictEqual(result.value,args) ? "valid" : "coercion";
    const reasons = result.errors.map(err => {
      if (err.keyword === "maxLength" && err.path === "/script") return "script_length";
      return ["required","type","enum","minLength","maxLength","maxItems","minItems","minimum","maximum","additionalProperties"]
        .includes(err.keyword) ? err.keyword : "invalid";
    });
    return Array.from(new Set(reasons)).sort().join("+");
  });
}
process.stdout.write(JSON.stringify(rows.map(check)));
