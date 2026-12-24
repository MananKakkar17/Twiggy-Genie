import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import Icon from "../../components/Icon.jsx";
import usePageTitle from "../../hooks/usePageTitle.js";
import { api } from "../../lib/api.js";
import { seconds } from "../../lib/money.js";

function Stat({ label, value, note }) {
  return (
    <div className="stat">
      <span className="muted">{label}</span>
      <b>{value}</b>
      {note ? <span className="muted">{note}</span> : null}
    </div>
  );
}

function RunDetail({ id }) {
  const [state, setState] = useState({ phase: "loading", run: null });
  useEffect(() => {
    const controller = new AbortController();
    api
      .run(id, controller.signal)
      .then((run) => setState({ phase: "ready", run }))
      .catch(() => {
        if (!controller.signal.aborted) setState({ phase: "error", run: null });
      });
    return () => controller.abort();
  }, [id]);
  if (state.phase === "loading") return <div className="skeleton" style={{ height: 160 }} />;
  if (state.phase === "error") return <p className="muted">Couldn't load that run.</p>;
  const { run } = state;
  return (
    <div className="stack">
      <p>
        <b>“{run.user_text}”</b>
      </p>
      <p className="muted mono">
        {run.status}, {run.llm_calls} model calls, {run.tool_calls} tool calls, {seconds(run.latency_ms)}, {run.prompt_tokens + run.completion_tokens} tokens ({run.cached_tokens} cached), ${run.cost_usd.toFixed(4)}
      </p>
      <ol className="steps">
        {run.steps.map((step) => (
          <li key={step.seq} className={`step ${step.ok ? "" : "is-bad"}`}>
            <span className="step-kind mono">{step.kind}</span>
            <b className="mono">{step.name}</b>
            <span className="muted mono">{step.ms} ms</span>
            {!step.ok ? <span className="pill pill-danger">blocked or failed</span> : null}
          </li>
        ))}
      </ol>
    </div>
  );
}

export default function RunsPage() {
  usePageTitle("Agent runs");
  const [params, setParams] = useSearchParams();
  const [state, setState] = useState({ phase: "loading", runs: [], metrics: null });
  const selected = params.get("run");

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([api.runs({ limit: 20 }, controller.signal), api.metrics({}, controller.signal)])
      .then(([runs, metrics]) => setState({ phase: "ready", runs: runs.runs, metrics }))
      .catch((error) => {
        if (!controller.signal.aborted) setState({ phase: "error", runs: [], metrics: null, error });
      });
    return () => controller.abort();
  }, []);

  const m = state.metrics;
  return (
    <div className="page stack">
      <div className="page-head">
        <div>
          <h1>Agent runs</h1>
          <p className="muted">Every message you send leaves a trace: which model, which tools, how long, what it cost.</p>
        </div>
      </div>
      {state.phase === "loading" ? <div className="skeleton" style={{ height: 160 }} /> : null}
      {state.phase === "error" ? <p className="form-error">{state.error?.message}</p> : null}
      {m ? (
        <>
          <section className="stats" aria-label="Totals">
            <Stat label="Runs" value={m.runs} />
            <Stat label="Tool calls per run" value={m.avg_tool_calls} note={`${m.avg_llm_calls} model calls`} />
            <Stat label="Median time" value={m.latency_ms_p50 == null ? "none yet" : seconds(m.latency_ms_p50)} note={m.latency_ms_p95 == null ? "" : `95th ${seconds(m.latency_ms_p95)}`} />
            <Stat label="Cache hit" value={`${Math.round(m.cache_hit_ratio * 100)}%`} note={`${m.cached_tokens} of ${m.prompt_tokens} tokens`} />
            <Stat label="Cost" value={`$${m.cost_usd.toFixed(4)}`} />
            <Stat label="Actions blocked" value={m.blocked_actions} />
          </section>
          <div className="two-col">
            <section className="card">
              <h2 className="card-title">Runs</h2>
              {state.runs.length === 0 ? (
                <div className="empty">
                  <Icon name="activity" size={28} />
                  <h3>No runs yet</h3>
                  <p>Send Genie a message and its trace shows up here.</p>
                </div>
              ) : (
                <ul className="run-list">
                  {state.runs.map((run) => (
                    <li key={run.id}>
                      <button type="button" className="order-row" aria-pressed={selected === run.id} onClick={() => setParams({ run: run.id })}>
                        <span className="grow run-text">{run.user_text}</span>
                        <span className={`pill ${run.status === "ok" ? "" : "pill-warn"}`}>{run.status}</span>
                        <span className="muted mono">{seconds(run.latency_ms)}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </section>
            <section className="card">
              <h2 className="card-title">{selected ? "Run detail" : "Models"}</h2>
              {selected ? (
                <RunDetail id={selected} />
              ) : (
                <table className="table">
                  <caption className="sr-only">Free models and their limits</caption>
                  <thead>
                    <tr>
                      <th scope="col">Model</th>
                      <th scope="col">Status</th>
                      <th scope="col">Left today</th>
                    </tr>
                  </thead>
                  <tbody>
                    {m.models.map((row) => (
                      <tr key={row.model}>
                        <td className="mono">{row.model.split("/").pop()}</td>
                        <td>{row.available ? "ready" : `waiting ${Math.ceil(row.cooldown_seconds)}s`}</td>
                        <td className="mono">{row.remaining_requests_today ?? "unknown"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </section>
          </div>
        </>
      ) : null}
    </div>
  );
}
