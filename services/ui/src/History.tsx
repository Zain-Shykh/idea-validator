import { useEffect, useState, type FormEvent } from "react";
import type { Gateway } from "./api";
import { errorText } from "./api";
import type { CompareResponse } from "./contracts/CompareResponse";
import type { IdeaWithVerdict } from "./contracts/IdeaWithVerdict";
import type { IdeaVersionWithVerdict } from "./contracts/IdeaVersionWithVerdict";
import { percent, readable, scoreLabel, VerdictCard } from "./VerdictCard";

export function History({ api, onRun }: { api: Gateway; onRun: (id: string) => void }) {
  const [source, setSource] = useState<"" | "own" | "generated">("");
  const [ideas, setIdeas] = useState<IdeaWithVerdict[]>();
  const [selection, setSelection] = useState<IdeaWithVerdict>();
  const [versions, setVersions] = useState<IdeaVersionWithVerdict[]>();
  const [comparison, setComparison] = useState<CompareResponse>();
  const [historyError, setHistoryError] = useState("");
  const [versionError, setVersionError] = useState("");
  const [compareError, setCompareError] = useState("");
  const [comparing, setComparing] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    setIdeas(undefined);
    setHistoryError("");
    api.history(source || undefined, controller.signal).then(setIdeas).catch((err: unknown) => {
      if (!controller.signal.aborted) setHistoryError(errorText(err));
    });
    return () => controller.abort();
  }, [api, source]);

  useEffect(() => {
    if (!selection) return;
    const controller = new AbortController();
    setVersions(undefined);
    setVersionError("");
    api.versions(selection.id, controller.signal).then(setVersions).catch((err: unknown) => {
      if (!controller.signal.aborted) setVersionError(errorText(err));
    });
    return () => controller.abort();
  }, [api, selection]);

  async function compare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const a = String(data.get("first"));
    const b = String(data.get("second"));
    setCompareError("");
    setComparison(undefined);
    if (a === b) {
      setCompareError("Choose two different ideas.");
      return;
    }
    setComparing(true);
    try {
      setComparison(await api.compare(a, b));
    } catch (err) {
      setCompareError(errorText(err));
    } finally {
      setComparing(false);
    }
  }

  return <section>
    <div className="card-heading"><h2>Idea history</h2>
      <label>Source <select value={source} onChange={(event) => {
        setSelection(undefined);
        setComparison(undefined);
        setSource(event.target.value as typeof source);
      }}>
        <option value="">All ideas</option><option value="own">My ideas</option>
        <option value="generated">Discovered</option>
      </select></label>
    </div>
    {historyError && <p role="alert" className="error">{historyError}</p>}
    {!ideas && !historyError && <p role="status">Loading ideas…</p>}
    {ideas?.length === 0 && <p>No ideas in this view yet.</p>}
    {Boolean(ideas?.length) && <ul className="panel idea-list">{ideas?.map((idea) =>
      <li key={idea.id}><div><strong>{idea.title}</strong>
        <p className="muted">{idea.source === "own" ? "My idea" : "Discovered"} · {idea.versions?.length ?? 0} {idea.versions?.length === 1 ? "version" : "versions"}</p>
      </div><span>{idea.latest_verdict ? readable(idea.latest_verdict.verdict) : "Awaiting verdict"}</span>
        <button className="secondary" aria-label={`View versions for ${idea.title}`}
          onClick={() => setSelection(idea)}>View versions</button>
      </li>)}</ul>}
    {selection && <section aria-label="Idea versions">
      <h3>{selection.title} versions</h3>
      {versionError && <p role="alert" className="error">{versionError}</p>}
      {!versions && !versionError && <p role="status">Loading versions…</p>}
      {versions?.map((version) => <details className="panel" key={version.id}>
        <summary>Version {version.version} · {readable(version.origin)}</summary>
        <p>{version.text}</p>
        {version.verdict ?
          <VerdictCard card={version.verdict} title={selection.title} api={api} onRun={onRun} /> :
          <p>This version has no verdict yet.</p>}
      </details>)}
    </section>}
    {ideas && ideas.filter((idea) => idea.latest_verdict).length >= 2 && <section>
      <h3>Compare ideas</h3>
      <form onSubmit={compare} className="panel" key={source}>
        <div className="form-grid">
          {["first", "second"].map((slot) => <label key={slot}>{slot === "first" ? "First idea" : "Second idea"}
            <select required name={slot} defaultValue="">
              <option value="" disabled>Select an idea</option>
              {ideas.filter((idea) => idea.latest_verdict).map((idea) =>
                <option value={idea.id} key={idea.id}>{idea.title}</option>)}
            </select></label>)}
        </div>
        <button disabled={comparing}>Compare</button>
      </form>
    </section>}
    {compareError && <p role="alert" className="error">{compareError}</p>}
    {comparison && <div className="panel table-scroll">
      <table><caption>Verdict comparison</caption><thead><tr><th scope="col">Dimension</th>
        {[comparison.a, comparison.b].map((side) => <th scope="col" key={side.idea_id}>
          {side.title}<small>Version {side.version} · {readable(side.verdict)} · {scoreLabel(side.overall_score)}</small>
        </th>)}
      </tr></thead><tbody>{comparison.a.scores.map((left) => {
        const right = comparison.b.scores.find((score) => score.dimension === left.dimension);
        return <tr key={left.dimension}><th scope="row">{readable(left.dimension)}</th>
          {[left, right].map((item, index) => <td key={index}>{scoreLabel(item?.score)}
            {item && <><small>{percent(item.confidence)} confidence</small>
              <small>{item.evidence_ids.join(", ")}</small></>}</td>)}</tr>;
      })}</tbody></table>
    </div>}
  </section>;
}
