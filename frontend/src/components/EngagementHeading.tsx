// The top of a screen inside an engagement: back link, which client, and the screen's name.
import type { Engagement } from "../api";
import { href } from "../router";

export function EngagementHeading({ engagement, title }: { engagement: Engagement; title: string }) {
  return (
    <header className="space-y-1">
      <a
        href={href({ name: "engagement", id: engagement.id })}
        className="text-sm text-slate-600 hover:underline"
      >
        ← Back to engagement
      </a>
      <h1 className="text-2xl font-semibold">{title}</h1>
      <p className="text-slate-600">
        {engagement.client_name}, engagement {engagement.reference}
      </p>
    </header>
  );
}
