import assert from "node:assert/strict";
import { test } from "node:test";
import { gateway, shouldPoll } from "../src/api.ts";

test("uses runtime same-origin prefix and preserves the Validate body", async (t) => {
  const idea = { title: "Study rooms", text: "Find open rooms on campus" };
  t.mock.method(globalThis, "fetch", async (path: string, init: RequestInit) => {
    assert.equal(path, "/api/validate");
    assert.equal(init.method, "POST");
    assert.deepEqual(JSON.parse(String(init.body)), { idea });
    return Response.json({ run_id: "run_a1" }, { status: 202 });
  });

  assert.deepEqual(await gateway("/api").validate(idea), { run_id: "run_a1" });
});

test("requires a safe same-origin path", () => {
  for (const invalid of ["", "https://example.net", "//example.net", "/../api", "/api\nnext", "/api\n"]) {
    assert.throws(() => gateway(invalid), /same-origin/);
  }
});

test("polls active runs and stops on terminal states or an approval request", () => {
  assert.equal(shouldPoll("RUNNING"), true);
  assert.equal(shouldPoll("QUEUED"), true);
  assert.equal(shouldPoll("AWAITING_APPROVAL"), false);
  assert.equal(shouldPoll("COMPLETED"), false);
});
