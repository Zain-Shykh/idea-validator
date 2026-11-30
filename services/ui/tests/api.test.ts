import { afterEach, expect, test, vi } from "vitest";
import { consumeEvents, gateway, shouldPoll } from "../src/api";

afterEach(() => vi.unstubAllGlobals());

test("uses the runtime prefix, preserves Validate, and sends the bearer token", async () => {
  const idea = { title: "Study rooms", text: "Find open rooms on campus" };
  const fetcher = vi.fn<(path: string, init: RequestInit) => Promise<Response>>(async () =>
    Response.json({ run_id: "run_a9" }, { status: 202 }));
  vi.stubGlobal("fetch", fetcher);
  expect(await gateway("/api", "jwt").validate(idea)).toEqual({ run_id: "run_a9" });
  const [path, init] = fetcher.mock.calls[0];
  expect(path).toBe("/api/validate");
  expect(init.method).toBe("POST");
  expect(new Headers(init.headers).get("Authorization")).toBe("Bearer jwt");
  expect(JSON.parse(String(init.body))).toEqual({ idea });
});

test("requires a safe same-origin path", () => {
  for (const invalid of ["", "https://example.net", "//example.net", "/../api", "/api\nnext", "/api\n"]) {
    expect(() => gateway(invalid)).toThrow(/same-origin/);
  }
});

test("keeps the explicit A1 polling states", () => {
  expect(["RUNNING", "QUEUED", "AWAITING_APPROVAL", "COMPLETED"].map(shouldPoll))
    .toEqual([true, true, false, false]);
});

test("sends Last-Event-ID and reconstructs fragmented SSE frames", async () => {
  const encoded = new TextEncoder().encode(
    ': ping\r\n\r\nid: 12-1\r\nevent: step_started\r\ndata: {"message":"évidence"}\r\n\r\n',
  );
  const response = new Response(new ReadableStream({
    start(controller) {
      for (const byte of encoded) controller.enqueue(Uint8Array.of(byte));
      controller.close();
    },
  }), { headers: { "Content-Type": "text/event-stream" } });
  const fetcher = vi.fn<(path: string, init: RequestInit) => Promise<Response>>(async () => response);
  vi.stubGlobal("fetch", fetcher);
  const events = await gateway("/api", "jwt").events("run_1", new AbortController().signal, "12-0");
  expect(new Headers(fetcher.mock.calls[0][1].headers).get("Last-Event-ID")).toBe("12-0");
  expect(new Headers(fetcher.mock.calls[0][1].headers).get("Authorization")).toBe("Bearer jwt");
  const callback = vi.fn();
  await consumeEvents(events, callback);
  expect(callback).toHaveBeenCalledExactlyOnceWith("12-1", { message: "évidence" });
});
