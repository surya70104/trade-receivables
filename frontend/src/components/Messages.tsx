// Loading, success and error messages, and the shared look of cards, fields and buttons.
import type { ReactNode } from "react";

import { ApiError } from "../api";

export const CARD = "rounded-xl border border-slate-200 bg-white p-5 shadow-sm";
// The look of the engagement screen, the same as the engagements list.
export const PANEL = "rounded-xl border border-slate-200 bg-white p-5 shadow-sm";
export const INPUT =
  "mt-1 block w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm shadow-xs focus:border-green-500 focus:outline-2 focus:outline-green-200";
export const BUTTON =
  "cursor-pointer rounded-lg bg-green-300 px-4 py-2 text-sm font-semibold text-green-950 shadow-sm transition-colors hover:bg-green-400 disabled:cursor-not-allowed disabled:opacity-50";
export const BUTTON_PLAIN =
  "cursor-pointer rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 transition-colors hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50";

export function Loading({ what }: { what: string }) {
  return (
    <p role="status" className="text-slate-600">
      Loading {what}…
    </p>
  );
}

export function Success({ children }: { children: ReactNode }) {
  return (
    <div role="status" className="rounded border border-green-300 bg-green-50 p-3 text-green-900">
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
    <div role="alert" className="rounded border border-red-300 bg-red-50 p-3 text-red-900">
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
