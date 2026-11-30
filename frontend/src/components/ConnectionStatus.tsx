// Whether the backend and database answer. Shown at the top of every screen.
import { useCallback, useEffect, useState } from "react";

import { type Health, getHealth } from "../api";
import { BUTTON_PLAIN } from "./Messages";

type State =
  | { kind: "checking" }
  | { kind: "connected"; health: Health }
  | { kind: "failed" };

const DATABASE_TEXT: Record<Health["database"], string> = {
  not_configured: "Database: not set up yet",
  connected: "Database: connected",
  unreachable: "Database: cannot be reached",
};

export function ConnectionStatus() {
  const [state, setState] = useState<State>({ kind: "checking" });

  const check = useCallback(async () => {
    setState({ kind: "checking" });
    try {
      setState({ kind: "connected", health: await getHealth() });
    } catch {
      setState({ kind: "failed" });
    }
  }, []);

  useEffect(() => {
    void check();
  }, [check]);

  return (
    <div className="flex flex-wrap items-center gap-2 text-sm" aria-live="polite">
      {state.kind === "checking" && <span className="text-slate-600">Checking connection…</span>}
      {state.kind === "connected" && (
        <>
          <span className="text-green-700">Backend: connected</span>
          <span
            className={state.health.database === "connected" ? "text-green-700" : "text-red-700"}
          >
            {DATABASE_TEXT[state.health.database]}
          </span>
        </>
      )}
      {state.kind === "failed" && (
        <span className="text-red-700">Backend: not connected. Check that it is running.</span>
      )}
      <button
        type="button"
        className={BUTTON_PLAIN}
        onClick={() => void check()}
        disabled={state.kind === "checking"}
      >
        Check again
      </button>
    </div>
  );
}
