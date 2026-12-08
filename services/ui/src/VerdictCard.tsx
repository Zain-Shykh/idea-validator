import { useEffect, useId, useState } from "react";
import type { Gateway } from "./api";
import { errorText } from "./api";
import type { EvidenceResponse } from "./contracts/EvidenceResponse";
import type { Verdict } from "./contracts/Verdict";
import type { WhatIfProposal } from "./contracts/WhatIfProposalsResponse";

export const readable = (value: string) => value.replaceAll("_", " ");
export const percent = (value: number) => `${Math.round(value * 100)}%`;
export const scoreLabel = (score: number | null | undefined) => score == null ? "Not scored" : String(score);

// The reason quotes the scorer; M11 then subtracts a penalty for each upheld skeptic objection.
const loweredFrom = (score: number | null | undefined, reason: string) => {
  const quoted = Number(/ ([\d.]+)\/5 from /.exec(reason)?.[1]);
  return score != null && quoted > score ? quoted : undefined;
};

export function VerdictCard({ card: initial, title, onRun, api, reason, gaps }: {
  card: Verdict; title: string; onRun: (id: string) => void; api: Gateway; reason?: string; gaps?: string[];
}) {
  const [revision, setRevision] = useState<Verdict>();
  const [proposals, setProposals] = useState<WhatIfProposal[]>();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const scope = useId();
  const card = revision ?? initial;
  const [resolveSources, setResolveSources] = useState(false);
  const [sources, setSources] = useState<EvidenceResponse>();
  const [sourceError, setSourceError] = useState("");
  const { idea_id: ideaId, version } = card;
  useEffect(() => {
    if (!resolveSources) return;
    const controller = new AbortController();
    setSources(undefined);
    setSourceError("");
    api.evidence(ideaId, version, controller.signal).then((reply) => {
      if (!controller.signal.aborted) setSources(reply);
    }).catch((err: unknown) => {
      if (!controller.signal.aborted) setSourceError(errorText(err));
    });
    return () => controller.abort();
  }, [api, ideaId, version, resolveSources]);
  const evidence = [...new Set(card.scores.flatMap((score) => score.evidence_ids))];

  async function act(task: () => Promise<void>) {
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await task();
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  }

  return <article className="panel verdict">
    <div className="card-heading">
      <div><h3>{title}</h3><p className="muted">Version {card.version}</p></div>
      <span className={`verdict-label verdict-${card.verdict.toLowerCase()}`}>{readable(card.verdict)}</span>
    </div>
    {reason && <p>{reason}</p>}
    {Boolean(gaps?.length) && <>
      <h4>Complaints and missing features found</h4>
      <ul>{gaps?.map((gap) => <li key={gap}>{gap}</li>)}</ul>
    </>}
    <div className="facts">
      <div><span>Overall</span><strong>{scoreLabel(card.score)}{card.score != null && " / 100"}</strong></div>
      <div><span>Confidence</span><strong>{percent(card.confidence)}</strong></div>
      <div><span>Stability</span><strong>{card.stability}</strong></div>
      {card.from_cache && <span className="subtle-tag">Cached verdict</span>}
    </div>
    {Boolean(card.missing?.length) && <section className="notice">
      <h4>Missing evidence</h4><ul>{card.missing?.map((item) => <li key={item}>{item}</li>)}</ul>
    </section>}
    <div>
      <h4>Decision gates</h4>
      <dl className="gates">{Object.entries(card.gates).map(([gate, result]) => <div key={gate}>
        <dt>{readable(gate)}</dt><dd>{readable(result)}</dd>
        {card.gate_details?.[gate] && <dd className="muted">{card.gate_details[gate]}</dd>}
      </div>)}</dl>
    </div>
    {card.stability === "BORDERLINE" && <section className="notice">
      <h4>What could flip the verdict?</h4>
      <p>{card.sensitivity.flipped} of {card.sensitivity.runs} sensitivity checks changed the result.</p>
      {Boolean(card.flips?.length) && <ul>{card.flips?.map((flip) => <li key={flip}>{flip}</li>)}</ul>}
    </section>}
    <div className="table-scroll">
      <table><caption>Dimension scores and evidence</caption>
        <thead><tr><th scope="col">Dimension</th><th scope="col">Score / 5</th><th scope="col">Weight</th><th scope="col">Evidence and rationale</th></tr></thead>
        <tbody>{card.scores.map((item) => <tr key={item.dimension}>
          <th scope="row">{readable(item.dimension)}</th>
          <td>{scoreLabel(item.score)}<small>{percent(item.confidence)} confidence</small>
            {loweredFrom(item.score, item.reason) !== undefined &&
              <small>Lowered from {loweredFrom(item.score, item.reason)} after skeptic objections</small>}
          </td>
          <td>{card.weights[item.dimension]}%</td>
          <td><p>{item.reason}</p>
            <div className="citation-list">{item.evidence_ids.map((id) =>
              <a href={`#${scope}-${id.replace("#", "-")}`} key={id} onClick={() => setResolveSources(true)}>{id}</a>)}</div>
            {item.score != null && item.evidence_ids.length > 0 &&
              <button className="text-button" disabled={busy} onClick={() => void act(async () => {
                const reply = await api.challenge(card.idea_id, card.version, `claim_${item.dimension}`);
                setRevision(reply.verdict);
                setProposals(undefined);
                setMessage(`Claim ${reply.outcome}. ${reply.rationale}`);
              })}>Challenge {readable(item.dimension)}</button>}
          </td>
        </tr>)}</tbody>
      </table>
    </div>
    {evidence.length > 0 && <section>
      <h4>Evidence references</h4>
      {!resolveSources && <button type="button" className="secondary" onClick={() => setResolveSources(true)}>Load source links</button>}
      {resolveSources && !sources && !sourceError && <p role="status">Loading source links…</p>}
      {sourceError && <p role="alert" className="error">{sourceError}</p>}
      <ul className="evidence">{evidence.map((id) => {
        const source = sources?.items.find((item) => item.evidence_id === id);
        return <li tabIndex={-1} id={`${scope}-${id.replace("#", "-")}`} key={id}>
          <code>{id}</code>
          <small>{card.scores.filter((item) => item.evidence_ids.includes(id))
            .map((item) => readable(item.dimension)).join(", ")}</small>
          {source ? <>
            <p>{source.quote}</p>
            {/^https?:\/\//i.test(source.url) && <a href={source.url} target="_blank" rel="noreferrer">
              Open source · {source.source}</a>}
          </> : sources && <small>Source unavailable</small>}
        </li>;
      })}</ul>
    </section>}
    {message && <p role="status" className="notice">{message}</p>}
    {error && <p role="alert" className="error">{error}</p>}
    <div><button className="secondary" disabled={busy} onClick={() => void act(async () => {
      const reply = await api.proposals(card.idea_id, card.version);
      setProposals(reply.proposals);
    })}>What would make this GO?</button></div>
    {proposals?.length === 0 && <p role="status">No change proposals are available for this verdict.</p>}
    {Boolean(proposals?.length) && <ul className="proposals">{proposals?.map((proposal) =>
      <li key={proposal.proposal_id}><span>{proposal.concrete_change}</span>
        <button disabled={busy} onClick={() => void act(async () => {
          const next = await api.apply(card.idea_id, card.version, proposal.proposal_id);
          onRun(next.run_id);
        })}>Apply change</button>
      </li>)}</ul>}
  </article>;
}
