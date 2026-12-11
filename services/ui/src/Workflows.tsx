import { useEffect, useRef, useState, type FormEvent } from "react";
import { isTerminal, type Gateway, type Run, errorText } from "./api";
import { readable, VerdictCard } from "./VerdictCard";
import type { RunEvent } from "./contracts/RunEvent";

export type ActiveRun = { id: string; title?: string };
type Message = { from: "You" | "Assistant"; text: string };
type Activity = { run?: Run; events: RunEvent[]; issue: string; connecting: boolean };

export function Workflows({ api, active, onRun, activity }: {
  api: Gateway; active?: ActiveRun; onRun: (run: ActiveRun) => void; activity: Activity;
}) {
  const [workflow, setWorkflow] = useState<"validate" | "discover" | "chat">("validate");
  const [chat, setChat] = useState<Message[]>([]);
  const [replies, setReplies] = useState<string[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const { run, events, issue, connecting } = activity;
  const [titles, setTitles] = useState<Record<string, string>>({});
  const finishedDiscover = run?.workflow === "discover" && run.status === "COMPLETED" ? run.run_id : undefined;
  useEffect(() => {
    if (!finishedDiscover) return;
    const controller = new AbortController();
    api.history("generated", controller.signal).then((ideas) => {
      if (!controller.signal.aborted) setTitles(Object.fromEntries(ideas.map((idea) => [idea.id, idea.title])));
    }).catch(() => undefined);
    return () => controller.abort();
  }, [api, finishedDiscover]);
  const last = events.at(-1);
  const feed = useRef<HTMLOListElement>(null);
  useEffect(() => {
    if (feed.current) feed.current.scrollTop = feed.current.scrollHeight;
  }, [last?.seq]);
  const spend = last?.spend ?? run?.spend;
  const activeAgent = [...events].reverse().find((event) => event.agent)?.agent;
  const approval = run?.status === "AWAITING_APPROVAL" ? run.pending?.approval : null;
  const questions = run?.status === "AWAITING_INPUT" ? run.pending?.questions : null;
  const runPending = Boolean(active && (!run || !isTerminal(run.status)));

  async function act(task: () => Promise<void>) {
    setBusy(true);
    setError("");
    try {
      await task();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  function start(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    void act(async () => {
      if (workflow === "validate") {
        const title = String(data.get("title")).trim();
        const text = String(data.get("idea")).trim();
        if (!title || !text) throw Error("Enter a title and description.");
        const reply = await api.validate({ title, text });
        onRun({ id: reply.run_id, title });
      } else {
        const niche = String(data.get("niche")).trim();
        const reply = await api.discover({ niche_wish: niche || null, max_ideas: Number(data.get("count")) });
        onRun({ id: reply.run_id });
      }
    });
  }

  function answer(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!active || !questions?.length) return;
    const data = new FormData(event.currentTarget);
    void act(async () => {
      const answers = questions.map((question) => ({
        question_id: question.question_id,
        answer: String(data.get(question.question_id)).trim(),
      }));
      if (answers.some((item) => !item.answer)) throw Error("Answer each question before continuing.");
      const [first, ...rest] = answers;
      if (first) await api.answer(active.id, { answers: [first, ...rest] });
    });
  }

  const question = questions?.[replies.length];
  const outcome = run?.status === "COMPLETED" && run.result?.verdicts.length
    ? run.result.verdicts.map((card) => run.result?.reasons?.[card.idea_id] ?? card.verdict).join(" · ")
    : run && isTerminal(run.status) ? `The run ended: ${readable(run.status).toLowerCase()}.` : "";

  // One message box: an idea starts a Validate run, later messages answer its questions.
  function say(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const text = String(new FormData(form).get("message")).trim();
    if (!text) return;
    void act(async () => {
      if (active && question && questions) {
        const given = [...replies, text];
        if (given.length === questions.length) {
          const [first, ...rest] = questions.map((q, i) => ({ question_id: q.question_id, answer: given[i] ?? "" }));
          if (first) await api.answer(active.id, { answers: [first, ...rest] });
          setReplies([]);
        } else setReplies(given);
        setChat((before) => [...before, { from: "Assistant", text: question.text }, { from: "You", text }]);
      } else {
        const title = (text.split("\n")[0] ?? text).slice(0, 200);
        const reply = await api.validate({ title, text });
        setReplies([]);
        setChat([{ from: "You", text }]);
        onRun({ id: reply.run_id, title });
      }
      form.reset();
    });
  }

  return <section aria-label="Workflows">
    <h2>Explore an idea</h2>
    <div className="segmented" aria-label="Workflow">
      <button type="button" aria-pressed={workflow === "validate"} onClick={() => setWorkflow("validate")}>Validate</button>
      <button type="button" aria-pressed={workflow === "discover"} onClick={() => setWorkflow("discover")}>Discover</button>
      <button type="button" aria-pressed={workflow === "chat"} onClick={() => setWorkflow("chat")}>Chat</button>
    </div>
    {workflow === "chat" ? <form onSubmit={say} className="panel workflow-form" aria-label="Chat">
      <ol className="feed" aria-label="Conversation">
        <li><strong>Assistant</strong> Describe a project idea and I will check it.</li>
        {chat.map((m, i) => <li key={i}><strong>{m.from}</strong> {m.text}</li>)}
        {question && <li><strong>Assistant</strong> {question.text}</li>}
        {chat.length > 0 && outcome && <li><strong>Assistant</strong> {outcome}</li>}
      </ol>
      <label>Message <textarea name="message" rows={2} required maxLength={question ? 2000 : 5000} /></label>
      <div className="actions"><button disabled={busy || (runPending && !question)}>Send</button>
        {runPending && !question && <span className="muted">Working on it…</span>}</div>
    </form> : <form onSubmit={start} className="panel workflow-form" key={workflow}>
      {workflow === "validate" ? <>
        <label>Idea title <input name="title" maxLength={200} required placeholder="Campus room finder" /></label>
        <label>Idea description <textarea name="idea" rows={4} maxLength={5000} required
          placeholder="Describe the problem, who has it, and your proposed solution." /></label>
      </> : <>
        <label>Niche or topic <input name="niche" maxLength={500} placeholder="Optional, for example campus accessibility" /></label>
        <label>Maximum ideas <input type="number" name="count" required min={1} max={10} defaultValue={3} /></label>
      </>}
      <div className="actions"><button disabled={busy || runPending}>
        {workflow === "validate" ? "Validate idea" : "Discover ideas"}</button>
        {runPending && <button type="button" className="secondary" onClick={() => onRun({ id: "" })}>Stop watching</button>}
      </div>
    </form>}
    {error && <p role="alert" className="error">{error}</p>}
    {active && <section aria-label="Run activity">
      <div className="card-heading activity-header">
        <div><h3>Run activity</h3><p className="muted">{active.title ?? "Workflow run"}</p></div>
        <span className="subtle-tag" role="status">{readable(run?.status ?? "starting").toLowerCase()}</span>
      </div>
      {issue && <p role="alert" className="error">{issue}</p>}
      {connecting && <p className="muted" role="status">Connecting to activity stream…</p>}
      {spend && <div className="facts run-facts">
        <div><span>Agent</span><strong>{activeAgent ? readable(activeAgent) : "—"}</strong></div>
        <div><span>Spend</span><strong>${spend.cost_usd?.toFixed(4) ?? "0.0000"}{run && ` / $${run.budget.max_cost_usd}`}</strong></div>
        <div><span>Pages</span><strong>{spend.pages ?? 0}{run && ` / ${run.budget.max_pages}`}</strong></div>
        <div><span>Tokens</span><strong>{spend.tokens ?? 0}{run && ` / ${run.budget.max_tokens}`}</strong></div>
        <div><span>Steps</span><strong>{spend.steps ?? 0}{run && ` / ${run.budget.max_steps}`}</strong></div>
      </div>}
      {events.length > 0 && <ol ref={feed} className="panel feed" role="log" aria-label="Agent events">
        {events.map((item) => <li key={item.seq}>
          <span>{item.agent ? readable(item.agent) : "Workflow"}</span>
          <strong>{item.message}{typeof item.data?.tool === "string" && item.data.tool !== item.message && <small>{readable(item.data.tool)}</small>}</strong>
          <small>{readable(item.type)}</small>
        </li>)}
      </ol>}
      {approval && <div className="panel notice">
        <h4>Approve deep search?</h4>
        <p>Estimated cost ${approval.estimated_cost_usd.toFixed(2)} for {approval.estimated_pages} pages.</p>
        <div className="actions">{(["approve", "decline"] as const).map((decision) =>
          <button key={decision} disabled={busy} className={decision === "decline" ? "secondary" : ""}
            onClick={() => void act(() => api.approve(active.id, { approval_id: approval.approval_id, decision }))}>
            {decision === "approve" ? "Approve search" : "Decline search"}
          </button>)}</div>
      </div>}
      {workflow !== "chat" && Boolean(questions?.length) && <form className="panel notice" onSubmit={answer}>
        <h4>Clarify your idea</h4>
        {questions?.map((question) => <label key={question.question_id}>{question.text}
          <textarea required maxLength={2000} name={question.question_id} rows={2} /></label>)}
        <button disabled={busy}>Send answers</button>
      </form>}
      {run?.result?.verdicts.length === 0 && <p role="status">No ideas received a verdict for this run.</p>}
      {run?.result?.verdicts.map((card, index) => <VerdictCard key={`${card.idea_id}-${card.version}`}
        card={card} api={api}
        onRun={(id) => onRun({ id, title: run.workflow === "discover" ? titles[card.idea_id] : active.title })}
        reason={run.result?.reasons?.[card.idea_id]}
        gaps={run.result?.gaps?.[card.idea_id]}
        title={run.workflow === "discover" ? `Rank ${index + 1} · ${titles[card.idea_id] ?? card.idea_id}` : active.title ?? "Idea verdict"} />)}
    </section>}
  </section>;
}
