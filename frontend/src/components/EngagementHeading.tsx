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

/** "Execution · Step 2.2", found from the screen's title. */
function stepOf(id: string, title: string): string | null {
  const all = steps(id);
  const name = SAME_STEP[title] ?? title;
  for (const phase of PHASES) {
    const step = all[phase.key].find((s) => s.title === name);
    if (step) return `${phase.title} · Step ${step.number}`;
  }
  return null;
}

export function EngagementHeading({ engagement, title }: { engagement: Engagement; title: string }) {
  const step = stepOf(engagement.id, title);
  return (
    <header className="border-b border-slate-200 pb-4">
      <p className="text-xs text-slate-500">
        {engagement.client_name} · {engagement.reference}
        {step && ` · ${step}`}
      </p>
      <h1 className="mt-1 text-2xl break-words text-slate-900">{title}</h1>
      <p className="sr-only">
        {engagement.client_name}, engagement {engagement.reference}
      </p>
    </header>
  );
}
