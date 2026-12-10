import { BillsPage } from "./pages/BillsPage";
import { ChecksPage } from "./pages/ChecksPage";
import { ConfirmationsPage } from "./pages/ConfirmationsPage";
import { CustomersPage } from "./pages/CustomersPage";
import { EngagementPage } from "./pages/EngagementPage";
import { EngagementsPage } from "./pages/EngagementsPage";
import { ExceptionsPage } from "./pages/ExceptionsPage";
import { OperationalAgeingPage } from "./pages/OperationalAgeingPage";
import { PaperPage } from "./pages/PaperPage";
import { DisclosuresPage } from "./pages/DisclosuresPage";
import { ProceduresPage } from "./pages/ProceduresPage";
import { SectionPage } from "./pages/SectionPage";
import { StatutoryAgeingPage } from "./pages/StatutoryAgeingPage";
import { type ReactNode, useEffect, useState } from "react";

import { type Engagement, getEngagement } from "./api";
import { type Route, href, useRoute } from "./router";
import { setActor, useActor } from "./actor";
import { WorkflowNav, stepShown } from "./components/WorkflowNav";

/** A labelled slot on the right of the top bar. */
function Slot({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="border-l border-white/20 pl-4 leading-tight">
      <div className="text-xs text-white/65">{label}</div>
      <div className="mt-0.5 text-sm font-semibold text-white">{children}</div>
    </div>
  );
}

/** Who is working. Typed once; kept on this computer; not checked (there is no sign-in). */
function ActorBox() {
  const name = useActor();
  return (
    <label className="block border-l border-white/20 pl-4 leading-tight">
      <span aria-hidden="true" className="block text-xs text-white/65">
        Preparer
      </span>
      <span className="sr-only">Who is working (your name, typed)</span>
      <input
        className="mt-0.5 w-40 rounded-sm border border-white/30 bg-white/10 px-2 py-0.5 text-sm font-semibold text-white placeholder:font-normal placeholder:text-white/55 focus:border-white focus:outline-none"
        placeholder="Type your name"
        maxLength={100}
        autoComplete="off"
        value={name}
        onChange={(e) => setActor(e.target.value)}
      />
    </label>
  );
}

function Header({ route, engagement }: { route: Route; engagement: Engagement | null }) {
  const id = "id" in route ? route.id : null;
  const shown = id ? stepShown(route, id) : null;
  const crumbs: { label: string; to?: string }[] = [{ label: "Engagements", to: "#/" }];
  if (id && engagement) crumbs.push({ label: engagement.client_name, to: href({ name: "engagement", id }) });
  if (shown) crumbs.push({ label: `${shown.step.number} ${shown.step.title}` });
  const last = crumbs[crumbs.length - 1];
  if (last) delete last.to;
  return (
    <header className="sticky top-0 z-10 bg-navy-900 text-white">
      <div className="flex min-h-14 flex-wrap items-center justify-between gap-x-6 gap-y-2 px-4 py-2 sm:px-6">
        <div className="min-w-0">
          <a href="#/" aria-label="Trade Receivables" className="text-[0.95rem] font-semibold text-white hover:underline">
            Trade Receivables — Audit Working Papers
          </a>
          <nav aria-label="Breadcrumbs">
            <ol className="flex min-w-0 flex-wrap items-center gap-x-1.5 text-xs text-white/70">
              {crumbs.map((crumb, index) => (
                <li key={index} className="flex min-w-0 items-center gap-1.5">
                  {index > 0 && <span aria-hidden="true">/</span>}
                  {crumb.to ? (
                    <a href={crumb.to} className="truncate hover:text-white hover:underline">
                      {crumb.label}
                    </a>
                  ) : (
                    <span aria-current="page" className="truncate text-white/90">
                      {crumb.label}
                    </span>
                  )}
                </li>
              ))}
            </ol>
          </nav>
        </div>
        <div className="flex items-center gap-4">
          {shown && <Slot label="Workpaper">WP {shown.step.number}</Slot>}
          <ActorBox />
          {id && (
            <a
              href={href({ name: "paper", id })}
              className="rounded-sm border border-white/40 px-3 py-1.5 text-sm font-semibold text-white hover:bg-white/10"
            >
              Sign-off workpaper
            </a>
          )}
        </div>
      </div>
    </header>
  );
}

/** The engagement of the screen shown, for the top bar and the step list. */
function useEngagement(id: string | null): Engagement | null {
  const [found, setFound] = useState<Engagement | null>(null);
  useEffect(() => {
    setFound(null);
    if (!id) return;
    let wanted = true;
    getEngagement(id).then(
      (e) => wanted && setFound(e),
      () => undefined,
    );
    return () => {
      wanted = false;
    };
  }, [id]);
  return found;
}

export function App() {
  const route = useRoute();
  const engagementId = "id" in route ? route.id : null;
  const engagement = useEngagement(engagementId);
  return (
    <div className="min-h-screen text-slate-900">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-md focus:bg-white focus:px-3 focus:py-2 focus:text-slate-950 focus:ring-2 focus:ring-green-600"
        onClick={(e) => {
          e.preventDefault();
          document.getElementById("main")?.focus();
        }}
      >
        Skip to the screen
      </a>
      <Header route={route} engagement={engagement} />
      <div className={engagementId ? "lg:flex" : undefined}>
        {/* Inside an engagement, its steps are listed on the left in the order of the work. */}
        {engagementId && (
          <aside className="border-b border-slate-200 bg-slate-50 lg:sticky lg:top-14 lg:h-[calc(100vh-3.5rem)] lg:w-72 lg:shrink-0 lg:overflow-y-auto lg:border-r lg:border-b-0">
            <WorkflowNav route={route} id={engagementId} engagement={engagement} />
          </aside>
        )}
      <main
        id="main"
        tabIndex={-1}
        className={`min-w-0 flex-1 px-4 py-6 outline-none sm:px-8`}
      >
        {route.name === "engagements" && <EngagementsPage />}
        {/* The key clears forms and messages when a different engagement is opened. */}
        {route.name === "engagement" && <EngagementPage key={route.id} id={route.id} />}
        {/* A new key clears the filter box when the filter in the address changes. */}
        {route.name === "bills" && (
          <BillsPage key={`${route.id} ${route.customer ?? ""}`} view={route} />
        )}
        {route.name === "customers" && <CustomersPage id={route.id} page={route.page} />}
        {route.name === "operational-ageing" && (
          <OperationalAgeingPage key={route.id} view={route} />
        )}
        {route.name === "schedule-iii" && <StatutoryAgeingPage view={route} />}
        {route.name === "exceptions" && <ExceptionsPage key={route.id} view={route} />}
        {route.name === "checks" && <ChecksPage key={route.id} id={route.id} />}
        {route.name === "procedures" && <ProceduresPage key={route.id} id={route.id} />}
        {route.name === "disclosures" && <DisclosuresPage key={route.id} id={route.id} />}
        {route.name === "paper" && <PaperPage key={route.id} id={route.id} />}
        {route.name === "section" && (
          <SectionPage key={`${route.id} ${route.key}`} id={route.id} sectionKey={route.key} />
        )}
        {route.name === "confirmations" && <ConfirmationsPage key={route.id} view={route} />}
        {route.name === "not-found" && (
          <p>
            There is no screen at this address.{" "}
            <a href="#/" className="underline">
              Go to engagements
            </a>
          </p>
        )}
      </main>
      </div>
    </div>
  );
}
