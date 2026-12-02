// The top of a screen inside an engagement: back link, which client, and the screen's name.
import type { Engagement } from "../api";
import { href } from "../router";

export function EngagementHeading({ engagement, title }: { engagement: Engagement; title: string }) {
  return (
    <header className="space-y-3">
      <a
        href={href({ name: "engagement", id: engagement.id })}
        className="text-sm text-slate-600 hover:underline"
      >
        ← Back to engagement
      </a>
      <div className="flex flex-wrap items-center gap-4 rounded-2xl bg-slate-900 p-5 text-white shadow-md">
        <span
          aria-hidden="true"
          className="grid size-12 shrink-0 place-items-center rounded-xl bg-green-300 text-xl font-bold text-green-950 uppercase"
        >
          {engagement.client_name.charAt(0)}
        </span>
        <div className="min-w-0 flex-1">
          <h1 className="text-2xl font-semibold tracking-tight break-words">{title}</h1>
          <p className="text-slate-300">
            {engagement.client_name}, engagement {engagement.reference}
          </p>
        </div>
      </div>
    </header>
  );
}
