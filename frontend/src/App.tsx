import { useCallback, useEffect, useState } from "react";

import { type Health, getHealth } from "./api";

type State =
  | { kind: "checking" }
  | { kind: "connected"; health: Health }
  | { kind: "failed"; reason: string };

const DATABASE_TEXT: Record<Health["database"], string> = {
  not_configured: "not set up yet",
  connected: "connected",
  unreachable: "cannot be reached. Check that PostgreSQL is running and the settings are right.",
};

export function App() {
  const [state, setState] = useState<State>({ kind: "checking" });

  const check = useCallback(async () => {
    setState({ kind: "checking" });
    try {
      setState({ kind: "connected", health: await getHealth() });
    } catch (error) {
      const reason = error instanceof Error ? error.message : "Unknown error";
      setState({ kind: "failed", reason });
    }
  }, []);

  useEffect(() => {
    void check();
  }, [check]);

  return (
    <main className="mx-auto max-w-2xl p-8 text-slate-800">
      <p className="text-sm font-medium text-slate-500">OAK Audit</p>
      <h1 className="text-2xl font-semibold">Trade Receivables</h1>
      <p className="mt-2 text-slate-600">Database stage. No audit features yet.</p>

      <section className="mt-6 rounded-lg border border-slate-200 p-4" aria-live="polite">
        <h2 className="font-medium">Backend connection</h2>
        {state.kind === "checking" && <p className="mt-2">Checking…</p>}
        {state.kind === "connected" && (
          <>
            <p className="mt-2 text-green-700">Connected (version {state.health.version})</p>
            <p
              className={state.health.database === "unreachable" ? "text-red-700" : "text-slate-600"}
            >
              Database: {DATABASE_TEXT[state.health.database]}
            </p>
          </>
        )}
        {state.kind === "failed" && (
          <>
            <p className="mt-2 text-red-700">Not connected. Check that the backend is running.</p>
            <p className="text-sm text-slate-500">{state.reason}</p>
          </>
        )}
        <button
          type="button"
          className="mt-3 rounded border border-slate-300 px-3 py-1 text-sm disabled:opacity-50"
          onClick={() => void check()}
          disabled={state.kind === "checking"}
        >
          Check again
        </button>
      </section>
    </main>
  );
}
