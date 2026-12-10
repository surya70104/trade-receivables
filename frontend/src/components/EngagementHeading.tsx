// The top of a screen inside an engagement: which client, which step, and the screen's name.
import type { Engagement } from "../api";
import { PHASES, steps } from "./WorkflowNav";

export function BackLink({ to, children }: { to: string; children: string }) {
  return (
    <a href={to} className="inline-flex items-center gap-1 text-sm text-slate-500 hover:text-slate-900 hover:underline">
      <span aria-hidden="true">←</span>
      {children}
    </a>
  );
}

// Screens whose title differs from the name of their step.
const SAME_STEP: Record<string, string> = { Bills: "View bills", "Confirmations (SA 505)": "Confirmations" };

/** The phase and step number of a screen, found from its title. */
function stepOf(id: string, title: string): { phase: string; number: string } | null {
  const all = steps(id);
  const name = SAME_STEP[title] ?? title;
  for (const phase of PHASES) {
    const step = all[phase.key].find((s) => s.title === name);
    if (step) return { phase: phase.title, number: step.number };
  }
  return null;
}

export function EngagementHeading({ engagement, title }: { engagement: Engagement; title: string }) {
  const step = stepOf(engagement.id, title);
  return (
    <header className="border-b border-slate-200 pb-3">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <h1 className="text-2xl break-words text-slate-900">{title}</h1>
        {step && (
          <>
            <span className="rounded-sm border border-slate-200 bg-slate-100 px-2 py-0.5 text-sm font-semibold text-slate-700">
              WP {step.number}
            </span>
            <span className="text-sm text-slate-600">{step.phase} phase</span>
          </>
        )}
      </div>
      <p className="mt-0.5 text-sm text-slate-600">
        {engagement.client_name} · {engagement.reference}
      </p>
      <p className="sr-only">
        {engagement.client_name}, engagement {engagement.reference}
      </p>
    </header>
  );
}
