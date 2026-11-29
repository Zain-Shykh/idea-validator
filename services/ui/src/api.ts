export type Idea = { title: string; text: string };
export type Verdict = {
  verdict: string;
  score: number | null;
  missing: string[];
  scores: { dimension: string; score: number | null }[];
};
export type Run = {
  run_id: string;
  status: string;
  pending?: { approval?: { approval_id: string } };
  result?: { verdicts: Verdict[] };
};

export function gateway(base: string) {
  if (!/^\/[A-Za-z0-9_-]+(?:\/[A-Za-z0-9_-]+)*$/.test(base)) {
    throw new Error("The demo requires a same-origin API prefix.");
  }

  async function send<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
    const response = await fetch(base + path, {
      method: body === undefined ? "GET" : "POST",
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    });
    if (!response.ok) {
      const payload = await response.json().catch(() => null);
      throw new Error(payload?.error?.message ?? `Gateway returned HTTP ${response.status}.`);
    }
    return (response.status === 204 || path.endsWith("/approve"))
      ? undefined as T
      : response.json();
  }

  return {
    validate: (idea: Idea) => send<{ run_id: string }>("/validate", { idea }),
    run: (id: string, signal?: AbortSignal) =>
      send<Run>(`/runs/${encodeURIComponent(id)}`, undefined, signal),
    decline: (id: string, approvalId: string) =>
      send<void>(`/runs/${encodeURIComponent(id)}/approve`, {
        approval_id: approvalId,
        decision: "decline",
      }),
  };
}

export function shouldPoll(status: string): boolean {
  return status === "QUEUED" || status === "RUNNING";
}
