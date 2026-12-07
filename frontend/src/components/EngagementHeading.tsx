// The top of a screen inside an engagement: back link, which client, and the screen's name.
import type { Engagement } from "../api";
import { href } from "../router";

export function BackLink({ to, children }: { to: string; children: string }) {
  return (
    <a
      href={to}
      className="group inline-flex items-center gap-1.5 rounded-md text-sm font-medium text-slate-600 hover:text-green-800"
    >
      <span aria-hidden="true" className="transition-transform group-hover:-translate-x-0.5">
        ←
      </span>
      {children}
    </a>
  );
}

export function EngagementHeading({ engagement, title }: { engagement: Engagement; title: string }) {
  return (
    <header className="space-y-3">
      <BackLink to={href({ name: "engagement", id: engagement.id })}>Back to engagement</BackLink>
      <div className="ledger-band animate-rise flex flex-wrap items-center gap-4 rounded-2xl p-5 shadow-lg sm:p-6">
        <span
          aria-hidden="true"
          className="seal grid size-12 shrink-0 place-items-center rounded-xl text-2xl font-bold uppercase"
        >
          {engagement.client_name.charAt(0)}
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-[0.7rem] font-semibold tracking-[0.18em] text-amber-300/90 uppercase">
            {engagement.client_name} · {engagement.reference}
          </p>
          <h1 className="text-2xl tracking-tight break-words text-white sm:text-3xl">{title}</h1>
          <p className="sr-only">
            {engagement.client_name}, engagement {engagement.reference}
          </p>
        </div>
      </div>
    </header>
  );
}
