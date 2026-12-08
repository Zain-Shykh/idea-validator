// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "../src/App";
import { gateway } from "../src/api";
import { History } from "../src/History";
import { Ops } from "../src/Ops";
import { VerdictCard } from "../src/VerdictCard";
import { Workflows } from "../src/Workflows";
import type { StudentProfile } from "../src/contracts/StudentProfile";
import type { RunStatus } from "../src/contracts/RunStatus";
import type { Verdict } from "../src/contracts/Verdict";
import fixtures from "./fixtures/verdicts.json";

const evaluated = fixtures.evaluated as Verdict;
const insufficient = fixtures.insufficient as Verdict;
const timestamp = "2026-01-01T00:00:00Z";
const initialProfile: StudentProfile = {
  user_id: "00000000-0000-4000-8000-000000000001", version: 1,
  skills: ["Python"], interests: [], hours_per_week: 10, weeks_available: 8,
  team_size: 1, compute: "laptop", goal: "course_project",
};
const actions = (label: string) => screen.getByRole("button", { name: label });
const change = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });

afterEach(() => {
  cleanup();
  sessionStorage.clear();
  vi.unstubAllGlobals();
});

test("registers, signs in, loads a profile and saves only editable Gateway fields", async () => {
  const calls: string[] = [];
  vi.stubGlobal("fetch", vi.fn(async (path: string, options: RequestInit) => {
    calls.push(path);
    if (path === "/api/auth/register") {
      expect(JSON.parse(String(options.body))).toEqual({ email: "student@example.invalid", password: "example-pass" });
      return Response.json({ user_id: initialProfile.user_id }, { status: 201 });
    }
    if (path === "/api/auth/login") {
      return Response.json({ access_token: "test-token", token_type: "bearer", expires_in: 3600 });
    }
    expect(new Headers(options.headers).get("Authorization")).toBe("Bearer test-token");
    expect(path).toBe("/api/profile");
    if (options.method === "PUT") {
      const changed = JSON.parse(String(options.body));
      expect(changed).toEqual({
        skills: ["Python"], interests: [], hours_per_week: 16, weeks_available: 8, team_size: 1,
        compute: "free_gpu", goal: "course_project",
      });
      return Response.json({ ...initialProfile, ...changed, version: 2 });
    }
    return Response.json(initialProfile);
  }));

  render(<App apiBase="/api" />);
  fireEvent.click(actions("Create an account"));
  change("Email", "student@example.invalid");
  change("Password", "example-pass");
  fireEvent.click(actions("Create account"));
  await screen.findByDisplayValue("Python");
  change("Hours per week", "16");
  change("Compute", "free_gpu");
  fireEvent.click(actions("Save profile"));
  expect((await screen.findByText("Saved as version 2.")).getAttribute("role")).toBe("status");
  expect(calls).toEqual(["/api/auth/register", "/api/auth/login", "/api/profile", "/api/profile"]);
  fireEvent.click(actions("Sign out"));
  expect(screen.getByRole("heading", { name: "Sign in" })).toBeTruthy();
  expect(sessionStorage.getItem("ideaval.session")).toBeNull();
});

test("shows live tools, reconnects with the last ID, approves and sends clarifications", async () => {
  sessionStorage.setItem("ideaval.session", "test-token");
  let stage: RunStatus["status"] = "AWAITING_APPROVAL";
  const cursors: Array<string | null> = [];
  vi.stubGlobal("fetch", vi.fn(async (path: string, options: RequestInit) => {
    if (path === "/api/profile") return Response.json(initialProfile);
    expect(new Headers(options.headers).get("Authorization")).toBe("Bearer test-token");
    if (path === "/api/validate") {
      expect(JSON.parse(String(options.body))).toEqual({ idea: { title: "Study rooms", text: "Find open study rooms." } });
      return Response.json({ run_id: "run_1", idea_id: "idea_1", version: 1 }, { status: 202 });
    }
    if (path === "/api/runs/run_1/events") {
      const cursor = new Headers(options.headers).get("Last-Event-ID");
      cursors.push(cursor);
      return new Response(cursor ? ": ping\n\n" :
        'id: 101-0\nevent: tool_call\ndata: {"run_id":"run_1","seq":0,"agent":"scouts","message":"Searching sources","type":"tool_call","data":{"tool":"search_kb"},"spend":{"pages":2,"cost_usd":0.02}}\n\n',
      { headers: { "Content-Type": "text/event-stream" } });
    }
    if (path.endsWith("/approve")) {
      expect(JSON.parse(String(options.body))).toEqual({ approval_id: "approval_1", decision: "approve" });
      stage = "AWAITING_INPUT";
      return new Response(null, { status: 202 });
    }
    if (path.endsWith("/answer")) {
      expect(JSON.parse(String(options.body))).toEqual({ answers: [{ question_id: "q1", answer: "Undergraduates" }] });
      stage = "COMPLETED";
      return new Response(null, { status: 202 });
    }
    expect(path).toBe("/api/runs/run_1");
    const status: RunStatus = {
      run_id: "run_1", workflow: "validate", status: stage,
      created_at: timestamp, updated_at: timestamp,
      budget: { max_cost_usd: 1, max_tokens: 100, max_pages: 10, max_steps: 15 }, spend: {},
      pending: stage === "AWAITING_APPROVAL" ? {
        kind: "approval", approval: { approval_id: "approval_1", action: "deep_search", estimated_cost_usd: 0.12, estimated_pages: 3 },
      } : stage === "AWAITING_INPUT" ? {
        kind: "question", questions: [{ question_id: "q1", text: "Who is it for?" }],
      } : null,
      result: stage === "COMPLETED" ? { verdicts: [insufficient] } : null,
    };
    return Response.json(status);
  }));

  render(<App apiBase="/api" />);
  fireEvent.click(actions("Workflows"));
  change("Idea title", "Study rooms");
  change("Idea description", "Find open study rooms.");
  fireEvent.click(actions("Validate idea"));
  await screen.findByText("Searching sources");
  expect(screen.getByText("search kb")).toBeTruthy();
  expect(screen.getByText("Estimated cost $0.12 for 3 pages.")).toBeTruthy();
  await waitFor(() => expect(cursors).toContain("101-0"), { timeout: 3000 });
  fireEvent.click(actions("Approve search"));
  await screen.findByLabelText("Who is it for?", undefined, { timeout: 3600 });
  change("Who is it for?", "Undergraduates");
  fireEvent.click(actions("Send answers"));
  expect(await screen.findByText("INSUFFICIENT EVIDENCE", undefined, { timeout: 3600 })).toBeTruthy();
  expect(screen.getByRole("heading", { name: "Missing evidence" })).toBeTruthy();
}, 12_000);

test("shows ranked Discover cards and their reasons", async () => {
  sessionStorage.setItem("ideaval.session", "test-token");
  vi.stubGlobal("fetch", vi.fn(async (path: string, options: RequestInit) => {
    if (path === "/api/profile") return Response.json(initialProfile);
    if (path === "/api/discover") {
      expect(JSON.parse(String(options.body))).toEqual({ niche_wish: "libraries", max_ideas: 3 });
      return Response.json({ run_id: "run_1" }, { status: 202 });
    }
    if (path === "/api/ideas?source=generated") {
      return Response.json([{ id: "idea_1", title: "Room finder" }]);
    }
    if (path.endsWith("/events")) return new Response(": done\n\n", {
      headers: { "Content-Type": "text/event-stream" },
    });
    return Response.json({
      run_id: "run_1", status: "COMPLETED", workflow: "discover",
      budget: { max_cost_usd: 1, max_pages: 5 }, spend: {},
      result: { verdicts: [evaluated], reasons: { idea_1: "A good fit for the student profile." } },
    });
  }));
  render(<App apiBase="/api" />);
  fireEvent.click(actions("Workflows"));
  fireEvent.click(actions("Discover"));
  change("Niche or topic", "libraries");
  fireEvent.click(actions("Discover ideas"));
  expect(await screen.findByRole("heading", { name: "Rank 1 · Room finder" })).toBeTruthy();
  expect(screen.getByText("A good fit for the student profile.")).toBeTruthy();
});

test("renders all verdict dimensions, challenge feedback and a what-if run", async () => {
  vi.stubGlobal("fetch", vi.fn(async (path: string, options: RequestInit) => {
    if (path === "/api/ideas/idea_1/versions/1/evidence") {
      return Response.json({ items: [{
        evidence_id: "card_ab#c0", card_id: "card_ab", quote: "Open rooms can be hard to find.",
        source: "Study survey", url: "https://example.invalid/study", retrieved_at: "2026-01-01",
      }] });
    }
    const body = JSON.parse(String(options.body));
    if (path.endsWith("/challenge")) {
      expect(body).toEqual({ version: 1, claim_id: "claim_demand_pain" });
      return Response.json({ outcome: "defended", rationale: "The sources support the claim.", verdict: evaluated });
    }
    if (body.apply) {
      expect(body).toEqual({ version: 1, apply: "proposal_1" });
      return Response.json({ run_id: "run_2", new_version: 2 }, { status: 202 });
    }
    return Response.json({ proposals: [{ proposal_id: "proposal_1", concrete_change: "Focus on one campus" }] });
  }));
  const onRun = vi.fn();
  render(<VerdictCard card={{ ...evaluated, stability: "BORDERLINE", from_cache: true }}
    title="Study rooms" api={gateway("/api", "jwt")} onRun={onRun} />);
  expect(screen.getByRole("heading", { name: "What could flip the verdict?" })).toBeTruthy();
  expect(screen.getByText("Cached verdict")).toBeTruthy();
  expect(within(screen.getByRole("table")).getAllByRole("row")).toHaveLength(7);
  expect(screen.getAllByRole("link", { name: "card_ab#c0" }).length).toBeGreaterThan(0);
  fireEvent.click(actions("Load source links"));
  const source = await screen.findByRole("link", { name: "Open source · Study survey" });
  expect(source.getAttribute("href")).toBe("https://example.invalid/study");
  fireEvent.click(actions("Challenge demand pain"));
  expect(await screen.findByText(/Claim defended/)).toBeTruthy();
  fireEvent.click(actions("What would make this GO?"));
  expect(await screen.findByText("Focus on one campus")).toBeTruthy();
  fireEvent.click(actions("Apply change"));
  await waitFor(() => expect(onRun).toHaveBeenCalledExactlyOnceWith("run_2"));
});

test("loads selected versions, compares six dimensions and renders Ops totals", async () => {
  const first = { id: "idea_1", title: "Study rooms", source: "own", latest_verdict: evaluated, versions: [] };
  const second = { ...first, id: "idea_2", title: "Library planner" };
  const view = (idea: typeof first) => ({
    idea_id: idea.id, title: idea.title, version: 1, verdict: evaluated.verdict,
    scores: evaluated.scores, overall_score: evaluated.score,
  });
  vi.stubGlobal("fetch", vi.fn(async (path: string) => {
    if (path === "/api/ideas") return Response.json([first, second]);
    if (path === "/api/ideas/idea_1/versions") return Response.json([
      { id: "version_1", version: 1, origin: "initial", text: "A description" },
    ]);
    if (path === "/api/compare?a=idea_1&b=idea_2") return Response.json({ a: view(first), b: view(second) });
    expect(path).toBe("/api/ops/summary");
    return Response.json({
      generated_at: timestamp, runs_total: 12, verdicts_total: 9, total_cost_usd: 0.12,
      cost_per_verdict_usd: 0.0133, cache_hit_rate: 0.5, scorer_fallbacks: 1,
      blocked_injections: 0, verdict_counts: { GO: 9 }, approvals: {}, agent_latency: [],
    });
  }));
  const api = gateway("/api", "jwt");
  const history = render(<History api={api} onRun={() => undefined} />);
  fireEvent.click(await screen.findByRole("button", { name: "View versions for Study rooms" }));
  expect(await screen.findByText("Version 1 · initial")).toBeTruthy();
  change("First idea", "idea_1");
  change("Second idea", "idea_2");
  fireEvent.click(actions("Compare"));
  expect(within(await screen.findByRole("table", { name: "Verdict comparison" })).getAllByRole("row")).toHaveLength(7);
  history.unmount();
  render(<Ops api={api} />);
  expect(await screen.findByText("50%")).toBeTruthy();
  expect(screen.getByRole("table", { name: "Agent latency" })).toBeTruthy();
});

test("chat starts a Validate run from one message", async () => {
  const sent: unknown[] = [];
  const api = {
    validate: vi.fn(async (idea: unknown) => { sent.push(idea); return { run_id: "run_chat" }; }),
  } as unknown as ReturnType<typeof gateway>;
  const onRun = vi.fn();
  render(<Workflows api={api} onRun={onRun} activity={{ events: [], issue: "", connecting: false }} />);
  fireEvent.click(actions("Chat"));
  change("Message", "Lab booking\nStudents book benches.");
  fireEvent.click(actions("Send"));
  await waitFor(() => expect(onRun).toHaveBeenCalledWith({ id: "run_chat", title: "Lab booking" }));
  expect(sent).toEqual([{ title: "Lab booking", text: "Lab booking\nStudents book benches." }]);
  expect(within(screen.getByLabelText("Conversation")).getByText(/Students book benches/)).toBeTruthy();
});
