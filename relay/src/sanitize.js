// Rebuild an incoming OTLP/HTTP JSON logs payload from scratch, keeping only known fields.
// Anything unexpected is dropped, never forwarded. Returns null if the payload is not a review-bench event.

export const MAX_BYTES = 16 * 1024;
const MAX_RECORDS = 5;
const MAX_STRING = 64;

const RESOURCE_KEYS = new Set(["service.name", "service.version", "service.instance.id", "os.type"]);
const RECORD_KEYS = {
  "event.name": "string",
  version: "string",
  command: "string",
  ok: "bool",
  packs: "array",
  model_provider: "string",
  tasks: "int",
  duration_s: "number",
  python: "string",
};
const INSTALL_ID = /^[0-9a-f]{32}$/;
const SAFE = /^[A-Za-z0-9_.+\-]+$/;

function str(v) {
  return v && typeof v.stringValue === "string" && v.stringValue.length <= MAX_STRING && SAFE.test(v.stringValue)
    ? v.stringValue
    : null;
}

function keep(key, value, type) {
  if (type === "string") {
    const s = str(value);
    return s === null ? null : { key, value: { stringValue: s } };
  }
  if (type === "bool") {
    return value && typeof value.boolValue === "boolean" ? { key, value: { boolValue: value.boolValue } } : null;
  }
  if (type === "int") {
    const n = Number(value && value.intValue);
    return Number.isInteger(n) && n >= 0 && n < 1e6 ? { key, value: { intValue: String(n) } } : null;
  }
  if (type === "number") {
    const n = Number(value && (value.doubleValue ?? value.intValue));
    return Number.isFinite(n) && n >= 0 && n < 1e6 ? { key, value: { doubleValue: n } } : null;
  }
  if (type === "array") {
    const items = (value && value.arrayValue && value.arrayValue.values) || [];
    const clean = items.slice(0, 10).map(str).filter((s) => s !== null);
    return { key, value: { arrayValue: { values: clean.map((s) => ({ stringValue: s })) } } };
  }
  return null;
}

function attrs(list) {
  const out = {};
  for (const a of Array.isArray(list) ? list : []) {
    if (a && typeof a.key === "string") out[a.key] = a.value;
  }
  return out;
}

export function sanitize(payload, nowNanos) {
  const rl = payload && Array.isArray(payload.resourceLogs) && payload.resourceLogs[0];
  if (!rl || payload.resourceLogs.length !== 1) return null;
  const res = attrs(rl.resource && rl.resource.attributes);
  if (str(res["service.name"]) !== "review-bench") return null;
  const installId = res["service.instance.id"] && res["service.instance.id"].stringValue;
  if (!INSTALL_ID.test(installId || "")) return null;

  const resource = [];
  for (const key of RESOURCE_KEYS) {
    const kept = keep(key, res[key], "string");
    if (kept) resource.push(kept);
  }
  const records = [];
  for (const sl of (Array.isArray(rl.scopeLogs) ? rl.scopeLogs : []).slice(0, 1)) {
    for (const r of (Array.isArray(sl.logRecords) ? sl.logRecords : []).slice(0, MAX_RECORDS)) {
      const a = attrs(r.attributes);
      if (str(a["event.name"]) !== "review_bench.command") continue;
      const clean = [];
      for (const [key, type] of Object.entries(RECORD_KEYS)) {
        const kept = keep(key, a[key], type);
        if (kept) clean.push(kept);
      }
      const command = str(a.command) || "unknown";
      const ok = a.ok && a.ok.boolValue === true;
      records.push({
        timeUnixNano: nowNanos, // server time; client clocks are not trusted
        observedTimeUnixNano: nowNanos,
        severityNumber: 9,
        severityText: "INFO",
        body: { stringValue: `${command} ${ok ? "ok" : "failed"}` },
        eventName: "review_bench.command",
        attributes: clean,
      });
    }
  }
  if (!records.length) return null;
  return {
    installId,
    payload: {
      resourceLogs: [{
        resource: { attributes: resource },
        scopeLogs: [{ scope: { name: "review_bench.usage" }, logRecords: records }],
      }],
    },
  };
}
