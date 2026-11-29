import { useEffect, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import { gateway, shouldPoll, type Run } from "./api.ts";
import "./style.css";

declare global {
  interface Window {
    ideaValidator?: { apiBase: string };
  }
}

function Demo({ api }: { api: ReturnType<typeof gateway> }) {
  const [runId, setRunId] = useState<string>();
  const [run, setRun] = useState<Run>();
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);
  const [pollAttempt, setPollAttempt] = useState(0);

  useEffect(() => {
    if (!runId) return;
    const controller = new AbortController();
    const deadline = Date.now() + 90_000;
    let timer: number | undefined;
    async function poll() {
      try {
        const status = await api.run(runId!, controller.signal);
        if (controller.signal.aborted) return;
        setRun(status);
        if (shouldPoll(status.status)) {
          if (Date.now() >= deadline) throw new Error("The run did not finish in 90 seconds.");
          timer = window.setTimeout(poll, 750);
        }
      } catch (err) {
        if (!controller.signal.aborted) setError(String(err));
      }
    }
    void poll();
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [api, runId, pollAttempt]);

  async function validate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setSending(true);
    setError("");
    setRun(undefined);
    setRunId(undefined);
    try {
      const result = await api.validate({
        title: String(data.get("title")).trim(),
        text: String(data.get("idea")).trim(),
      });
      setRunId(result.run_id);
    } catch (err) {
      setError(String(err));
    } finally {
      setSending(false);
    }
  }

  async function decline(approvalId: string) {
    if (!runId) return;
    setSending(true);
    setError("");
    try {
      await api.decline(runId, approvalId);
      setRun(undefined);
      setPollAttempt((attempt) => attempt + 1);
    } catch (err) {
      setError(String(err));
    } finally {
      setSending(false);
    }
  }

  const approval = run?.status === "AWAITING_APPROVAL" ? run.pending?.approval : undefined;
  const card = run?.result?.verdicts[0];
  return (
    <main>
      <header>
        <p className="eyebrow">Development demo</p>
        <h1>Idea Validator</h1>
        <p>Submit an idea to see how the verdict engine responds to an empty evidence index.</p>
      </header>

      <form onSubmit={validate}>
        <label htmlFor="title">Idea title</label>
        <input id="title" name="title" maxLength={200} required defaultValue="Campus room finder" />
        <label htmlFor="idea">Idea description</label>
        <textarea id="idea" name="idea" maxLength={5000} rows={4} required
          defaultValue="Help students find available study rooms between classes." />
        <button disabled={sending || Boolean(runId && !error && (!run || shouldPoll(run.status)))}>
          Validate idea
        </button>
      </form>

      <section aria-live="polite" aria-label="Run results">
        {error && <p role="alert" className="error">{error}</p>}
        {runId && <p>Run status <strong>{run?.status.toLowerCase().replaceAll("_", " ") ?? "starting"}</strong></p>}
        {approval && <button disabled={sending} onClick={() => void decline(approval.approval_id)}>
          Continue without deep search
        </button>}
        {card && <article>
          <h2>{card.verdict.replaceAll("_", " ")}</h2>
          <p>{card.score === null ? "No overall score" : `Overall score ${card.score}`}</p>
          {card.missing.length > 0 && <ul>{card.missing.map((item) => <li key={item}>{item}</li>)}</ul>}
        </article>}
      </section>
    </main>
  );
}

const root = createRoot(document.getElementById("root")!);
try {
  root.render(<Demo api={gateway(window.ideaValidator?.apiBase ?? "")} />);
} catch (err) {
  root.render(<main><h1>Idea Validator</h1><p role="alert">{String(err)}</p></main>);
}
