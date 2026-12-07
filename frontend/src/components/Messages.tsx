// Loading, success and error messages, and the shared look of cards, fields and buttons.
import type { ReactNode } from "react";

import { ApiError } from "../api";

export const CARD =
  "animate-rise rounded-2xl border border-slate-200/80 bg-white/90 p-5 shadow-sm ring-1 ring-white/60 backdrop-blur-[2px]";
// The look of the engagement screen, the same as the engagements list.
export const PANEL = CARD;
export const INPUT =
  "mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow-xs placeholder:text-slate-400 hover:border-slate-400 focus:border-green-600 focus:outline-none focus:ring-4 focus:ring-green-600/15";
export const BUTTON =
  "inline-flex min-h-10 cursor-pointer items-center justify-center gap-2 rounded-lg bg-green-800 px-4 py-2 text-sm font-semibold text-white shadow-sm ring-1 ring-green-950/20 ring-inset hover:bg-green-700 hover:shadow-md active:translate-y-px disabled:cursor-not-allowed disabled:opacity-50 disabled:hover:shadow-sm";
export const BUTTON_PLAIN =
  "inline-flex min-h-9 cursor-pointer items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 shadow-xs hover:border-slate-400 hover:bg-slate-50 hover:text-slate-900 active:translate-y-px disabled:cursor-not-allowed disabled:opacity-50";

export function Loading({ what }: { what: string }) {
  return (
    <p role="status" className="flex items-center gap-3 text-slate-600">
      <span
        aria-hidden="true"
        className="size-4 animate-spin rounded-full border-2 border-slate-300 border-t-green-700"
      />
      Loading {what}…
    </p>
  );
}

export function Success({ children }: { children: ReactNode }) {
  return (
    <div
      role="status"
      className="animate-rise rounded-xl border border-green-200 border-l-4 border-l-green-600 bg-green-50 p-3 text-green-900"
    >
      {children}
    </div>
  );
}

const MOST_ROWS = 200;

/** An error, with the row-by-row list when the backend refused a file. */
export function ErrorMessage({ error }: { error: unknown }) {
  if (!error) return null;
  const message = error instanceof Error ? error.message : "Something went wrong.";
  const problems = error instanceof ApiError ? error.problems : [];
  const count = error instanceof ApiError ? error.problemCount : 0;
  return (
    <div
      role="alert"
      className="animate-rise rounded-xl border border-red-200 border-l-4 border-l-red-600 bg-red-50 p-3 text-red-900"
    >
      <p>{message}</p>
      {problems.length > 0 && (
        <>
          <p className="mt-2 text-sm">
            {count} {count === 1 ? "problem" : "problems"}
            {count > problems.length ? `; the first ${Math.min(problems.length, MOST_ROWS)} are shown` : ""}
          </p>
          <div className="mt-1 max-h-80 overflow-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-red-300">
                  <th className="py-1 pr-3">Sheet</th>
                  <th className="py-1 pr-3">Row</th>
                  <th className="py-1 pr-3">Column</th>
                  <th className="py-1">Problem</th>
                </tr>
              </thead>
              <tbody>
                {problems.slice(0, MOST_ROWS).map((p, index) => (
                  <tr key={index} className="border-b border-red-200 align-top">
                    <td className="py-1 pr-3">{p.sheet ?? "—"}</td>
                    <td className="py-1 pr-3">{p.row ?? "—"}</td>
                    <td className="py-1 pr-3">{p.column ?? "—"}</td>
                    <td className="py-1">{p.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
