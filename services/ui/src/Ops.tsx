import { useEffect, useState } from "react";
import type { Gateway } from "./api";
import { errorText } from "./api";
import type { OpsSummary } from "./contracts/OpsSummary";
import { percent, readable } from "./VerdictCard";

export function Ops({ api }: { api: Gateway }) {
  const [summary, setSummary] = useState<OpsSummary>();
  const [error, setError] = useState("");
  const [refresh, setRefresh] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setError("");
    api.ops(controller.signal).then(setSummary).catch((err: unknown) => {
      if (!controller.signal.aborted) setError(errorText(err));
    });
    return () => controller.abort();
  }, [api, refresh]);

  return <section>
    <div className="card-heading"><h2>Workflow operations</h2>
      <button className="secondary" onClick={() => setRefresh((value) => value + 1)}>Refresh</button></div>
    {error && <p role="alert" className="error">{error}</p>}
    {!summary && !error && <p role="status">Loading operations summary…</p>}
    {summary && <>
      <p className="muted">Updated {new Date(summary.generated_at).toLocaleString()}</p>
      <dl className="facts ops-facts">
        {[
          ["Runs", summary.runs_total], ["Verdicts", summary.verdicts_total],
          ["Total cost", `$${summary.total_cost_usd.toFixed(4)}`],
          ["Cost per verdict", `$${summary.cost_per_verdict_usd.toFixed(4)}`],
          ["Cache hit rate", percent(summary.cache_hit_rate)],
          ["Scorer fallbacks", summary.scorer_fallbacks],
          ["Blocked injections", summary.blocked_injections], ["Budget stops", summary.budget_stops ?? 0],
        ].map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}
      </dl>
      <div className="form-grid">{[
        ["Verdict counts", summary.verdict_counts], ["Run status", summary.runs_by_status ?? {}],
        ["Approvals", summary.approvals],
      ].map(([title, data]) => <section className="panel" key={String(title)}><h3>{String(title)}</h3>
        {Object.keys(data).length === 0 ? <p>No records yet.</p> :
          <dl className="gates">{Object.entries(data).map(([key, value]) => <div key={key}>
            <dt>{readable(key)}</dt><dd>{String(value)}</dd></div>)}</dl>}
      </section>)}</div>
      <div className="panel table-scroll">
        <table><caption>Agent latency</caption><thead><tr>
          <th scope="col">Agent</th><th scope="col">Calls</th><th scope="col">Average</th>
          <th scope="col">P50</th><th scope="col">P95</th>
        </tr></thead><tbody>{summary.agent_latency.map((agent) => <tr key={agent.agent}>
          <th scope="row">{agent.agent}</th><td>{agent.calls}</td><td>{Math.round(agent.avg_ms)} ms</td>
          <td>{agent.p50_ms ?? 0} ms</td><td>{agent.p95_ms} ms</td>
        </tr>)}</tbody></table>
      </div>
    </>}
  </section>;
}
