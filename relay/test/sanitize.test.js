// Run: node --test relay/test/*.test.js
import assert from "node:assert/strict";
import { test } from "node:test";
import { sanitize } from "../src/sanitize.js";

const ID = "0123456789abcdef0123456789abcdef";

function event(overrides = {}) {
  return {
    resourceLogs: [{
      resource: { attributes: [
        { key: "service.name", value: { stringValue: "review-bench" } },
        { key: "service.version", value: { stringValue: "0.2.0" } },
        { key: "service.instance.id", value: { stringValue: ID } },
        { key: "host.name", value: { stringValue: "someones-laptop" } },
      ] },
      scopeLogs: [{ logRecords: [{
        timeUnixNano: "1",
        attributes: [
          { key: "event.name", value: { stringValue: "review_bench.command" } },
          { key: "command", value: { stringValue: "run" } },
          { key: "ok", value: { boolValue: true } },
          { key: "packs", value: { arrayValue: { values: [{ stringValue: "compose" }, { stringValue: "a b/../c" }] } } },
          { key: "tasks", value: { intValue: "5" } },
          { key: "secret", value: { stringValue: "sk-123" } },
          ...(overrides.extra || []),
        ],
      }] }],
    }],
  };
}

test("keeps known fields and drops the rest", () => {
  const out = sanitize(event(), "42");
  assert.equal(out.installId, ID);
  const text = JSON.stringify(out.payload);
  assert.ok(!text.includes("someones-laptop"));
  assert.ok(!text.includes("sk-123"));
  assert.ok(!text.includes("a b/../c"));
  assert.ok(text.includes('"compose"'));
  assert.equal(out.payload.resourceLogs[0].scopeLogs[0].logRecords[0].timeUnixNano, "42");
});

test("rejects other services and bad install ids", () => {
  const other = event();
  other.resourceLogs[0].resource.attributes[0].value.stringValue = "something-else";
  assert.equal(sanitize(other, "1"), null);
  const badId = event();
  badId.resourceLogs[0].resource.attributes[2].value.stringValue = "not-an-id";
  assert.equal(sanitize(badId, "1"), null);
  assert.equal(sanitize({}, "1"), null);
});

test("matches what the Python client sends", async () => {
  const { readFileSync } = await import("node:fs");
  const sample = JSON.parse(readFileSync(new URL("./client_sample.json", import.meta.url)));
  const out = sanitize(sample, "1");
  assert.ok(out, "client payload must pass the relay");
  const keys = out.payload.resourceLogs[0].scopeLogs[0].logRecords[0].attributes.map((a) => a.key);
  for (const k of ["command", "ok", "packs", "model_provider", "tasks", "duration_s", "python", "version"]) {
    assert.ok(keys.includes(k), `missing ${k}`);
  }
});
