import { useEffect, useState } from "react";
import { consumeEvents, GatewayError, isTerminal, type Gateway, type Run, errorText } from "./api";
import type { RunEvent } from "./contracts/RunEvent";

type Activity = { run?: Run; events: RunEvent[]; issue: string; connecting: boolean };

function pause(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve) => {
    function done() {
      window.clearTimeout(timer);
      signal.removeEventListener("abort", done);
      resolve();
    }
    const timer = window.setTimeout(done, ms);
    signal.addEventListener("abort", done, { once: true });
    if (signal.aborted) done();
  });
}

export function useRun(api: Gateway, id?: string) {
  const [activity, setActivity] = useState<Activity>({ events: [], issue: "", connecting: false });

  useEffect(() => {
    setActivity({ events: [], issue: "", connecting: Boolean(id) });
    if (!id) return;
    const runId = id;
    const controller = new AbortController();
    const { signal } = controller;
    let status: Run | undefined;
    let cursor: string | undefined;
    let finished = false;
    let fatal = false;

    function update(change: (previous: Activity) => Activity) {
      if (!signal.aborted) setActivity(change);
    }

    function failure(error: unknown) {
      if (error instanceof GatewayError && [401, 403, 404].includes(error.status)) fatal = true;
      update((current) => ({ ...current, issue: errorText(error), connecting: !fatal }));
    }

    async function poll() {
      while (!signal.aborted && !fatal) {
        try {
          status = await api.run(runId, signal);
          update((current) => ({ ...current, run: status }));
          if (isTerminal(status.status)) return;
        } catch (error) {
          if (!signal.aborted) failure(error);
        }
        await pause(2500, signal);
      }
    }

    async function follow() {
      let backoff = 750;
      while (!signal.aborted && !finished && !fatal) {
        update((current) => ({ ...current, connecting: true }));
        try {
          const response = await api.events(runId, signal, cursor);
          update((current) => ({ ...current, issue: "", connecting: false }));
          await consumeEvents(response, (eventId, event) => {
            if (event.run_id !== runId || eventId === cursor || signal.aborted) return;
            cursor = eventId;
            backoff = 750;
            finished = event.type === "run_finished";
            update((current) => ({ ...current, events: [...current.events.slice(-149), event] }));
          });
          if (finished || (status && isTerminal(status.status))) return;
        } catch (error) {
          if (!signal.aborted) failure(error);
        }
        await pause(backoff, signal);
        backoff = Math.min(backoff * 2, 8000);
      }
    }

    void poll();
    void follow();
    return () => controller.abort();
  }, [api, id]);

  return activity;
}
