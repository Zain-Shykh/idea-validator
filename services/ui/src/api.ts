import type { AnswerRequest } from "./contracts/AnswerRequest";
import type { ApproveRequest } from "./contracts/ApproveRequest";
import type { ChallengeResponse } from "./contracts/ChallengeResponse";
import type { CompareResponse } from "./contracts/CompareResponse";
import type { EvidenceResponse } from "./contracts/EvidenceResponse";
import type { DiscoverRequest } from "./contracts/DiscoverRequest";
import type { IdeaVersionWithVerdict } from "./contracts/IdeaVersionWithVerdict";
import type { IdeaWithVerdict } from "./contracts/IdeaWithVerdict";
import type { LoginRequest } from "./contracts/LoginRequest";
import type { OpsSummary } from "./contracts/OpsSummary";
import type { ProfileUpdate } from "./contracts/ProfileUpdate";
import type { RegisterRequest } from "./contracts/RegisterRequest";
import type { RegisterResponse } from "./contracts/RegisterResponse";
import type { RunAccepted } from "./contracts/RunAccepted";
import type { RunEvent } from "./contracts/RunEvent";
import type { RunStatus } from "./contracts/RunStatus";
import type { StudentProfile } from "./contracts/StudentProfile";
import type { TokenResponse } from "./contracts/TokenResponse";
import type { ValidateRequest } from "./contracts/ValidateRequest";
import type { WhatIfApplyResponse } from "./contracts/WhatIfApplyResponse";
import type { WhatIfProposalsResponse } from "./contracts/WhatIfProposalsResponse";

export const errorText = (error: unknown) => error instanceof Error ? error.message : String(error);

export type Idea = ValidateRequest["idea"];
export type Run = RunStatus;
export type Gateway = ReturnType<typeof gateway>;

export class GatewayError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

type Options = { method?: "POST" | "PUT"; body?: unknown; signal?: AbortSignal; headers?: HeadersInit };
const runPath = (id: string) => `/runs/${encodeURIComponent(id)}`;
const ideaPath = (id: string) => `/ideas/${encodeURIComponent(id)}`;

export function gateway(base: string, token?: string, onUnauthorized?: () => void) {
  if (!/^\/[A-Za-z0-9_-]+(?:\/[A-Za-z0-9_-]+)*$/.test(base) || /\s/.test(base)) {
    throw new Error("Configure a same-origin API prefix.");
  }

  async function request(path: string, options: Options = {}) {
    const headers = new Headers(options.headers);
    if (token) headers.set("Authorization", `Bearer ${token}`);
    if (options.body !== undefined) headers.set("Content-Type", "application/json");
    const response = await fetch(base + path, {
      method: options.method ?? "GET",
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: options.signal,
      cache: "no-store",
      redirect: "error",
    });
    if (!response.ok) {
      if (response.status === 401) onUnauthorized?.();
      const payload = await response.json().catch(() => null);
      throw new GatewayError(
        response.status, payload?.error?.message ?? `Gateway returned HTTP ${response.status}.`,
      );
    }
    return response;
  }

  async function json<T>(path: string, options?: Options): Promise<T> {
    return (await request(path, options)).json();
  }

  async function action(path: string, body: unknown): Promise<void> {
    await request(path, { method: "POST", body });
  }

  return {
    register: (body: RegisterRequest) => json<RegisterResponse>("/auth/register", { method: "POST", body }),
    login: (body: LoginRequest) => json<TokenResponse>("/auth/login", { method: "POST", body }),
    profile: (signal?: AbortSignal) => json<StudentProfile>("/profile", { signal }),
    saveProfile: (body: ProfileUpdate) => json<StudentProfile>("/profile", { method: "PUT", body }),
    validate: (idea: Idea) => json<RunAccepted>("/validate", { method: "POST", body: { idea } }),
    discover: (body: DiscoverRequest) => json<RunAccepted>("/discover", { method: "POST", body }),
    run: (id: string, signal?: AbortSignal) => json<Run>(runPath(id), { signal }),
    events: (id: string, signal: AbortSignal, cursor?: string) => request(`${runPath(id)}/events`, {
      signal, headers: cursor
        ? { Accept: "text/event-stream", "Last-Event-ID": cursor }
        : { Accept: "text/event-stream" },
    }),
    answer: (id: string, body: AnswerRequest) => action(`${runPath(id)}/answer`, body),
    approve: (id: string, body: ApproveRequest) => action(`${runPath(id)}/approve`, body),
    decline: (id: string, approvalId: string) => action(`${runPath(id)}/approve`, {
      approval_id: approvalId, decision: "decline",
    }),
    history: (source?: "own" | "generated", signal?: AbortSignal) =>
      json<IdeaWithVerdict[]>(source ? `/ideas?source=${source}` : "/ideas", { signal }),
    versions: (id: string, signal?: AbortSignal) =>
      json<IdeaVersionWithVerdict[]>(`${ideaPath(id)}/versions`, { signal }),
    evidence: (id: string, version: number, signal?: AbortSignal) =>
      json<EvidenceResponse>(`${ideaPath(id)}/versions/${version}/evidence`, { signal }),
    compare: (a: string, b: string, signal?: AbortSignal) =>
      json<CompareResponse>(`/compare?${new URLSearchParams({ a, b })}`, { signal }),
    challenge: (id: string, version: number, claim_id: string) =>
      json<ChallengeResponse>(`${ideaPath(id)}/challenge`, { method: "POST", body: { version, claim_id } }),
    proposals: (id: string, version: number) =>
      json<WhatIfProposalsResponse>(`${ideaPath(id)}/whatif`, { method: "POST", body: { version } }),
    apply: (id: string, version: number, apply: string) =>
      json<WhatIfApplyResponse>(`${ideaPath(id)}/whatif`, { method: "POST", body: { version, apply } }),
    ops: (signal?: AbortSignal) => json<OpsSummary>("/ops/summary", { signal }),
  };
}

export function shouldPoll(status: string): boolean {
  return status === "QUEUED" || status === "RUNNING";
}

export function isTerminal(status: string): boolean {
  return ["COMPLETED", "FAILED", "CANCELLED", "BUDGET_STOPPED"].includes(status);
}

/** Decode named SSE frames even when UTF-8 bytes or frame boundaries are split across reads. */
export async function consumeEvents(
  response: Response, onEvent: (id: string, event: RunEvent) => void,
): Promise<void> {
  if (!response.body || !response.headers.get("content-type")?.startsWith("text/event-stream")) {
    throw Error("Gateway returned an invalid event stream.");
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    while (true) {
      const { value, done } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      let boundary = /\r?\n\r?\n/.exec(buffer);
      while (boundary) {
        const lines = buffer.slice(0, boundary.index).split(/\r?\n/);
        buffer = buffer.slice(boundary.index + boundary[0].length);
        const id = lines.find((line) => line.startsWith("id:"))?.slice(3).trim();
        const data = lines.filter((line) => line.startsWith("data:"))
          .map((line) => line.slice(5).trimStart()).join("\n");
        if (id && data) onEvent(id, JSON.parse(data) as RunEvent);
        boundary = /\r?\n\r?\n/.exec(buffer);
      }
      if (done) break;
    }
  } finally {
    await reader.cancel().catch(() => undefined);
    reader.releaseLock();
  }
}
