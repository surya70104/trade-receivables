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
import { useRoute } from "./router";
import { setActor, useActor } from "./actor";
import { WorkflowNav } from "./components/WorkflowNav";

/** Who is working. Typed once; kept on this computer; not checked (there is no sign-in). */
function ActorBox() {
  const name = useActor();
  return (
    <label className="flex items-center gap-2 text-sm text-slate-600">
      <span className="hidden sm:inline">Who is working (your name, typed)</span>
      <span className="sr-only sm:hidden">Who is working (your name, typed)</span>
      <input
        className="w-44 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-sm text-slate-900 placeholder:text-slate-400 hover:border-slate-400 focus:border-green-600 focus:outline-none focus:ring-2 focus:ring-green-600/20"
        placeholder="Your name"
        maxLength={100}
        autoComplete="off"
        value={name}
        onChange={(e) => setActor(e.target.value)}
      />
    </label>
  );
}

function Header() {
  return (
    <header className="sticky top-0 z-10 border-b border-slate-200 bg-white">
      <div className="flex h-12 items-center justify-between gap-3 px-4 sm:px-6">
        <a href="#/" aria-label="Trade Receivables" className="flex items-baseline gap-2">
          <span className="font-semibold text-slate-900">Trade Receivables</span>
          <span className="hidden text-sm text-slate-500 sm:inline">Audit working papers</span>
        </a>
        <ActorBox />
      </div>
    </header>
  );
}

export function App() {
  const route = useRoute();
  const engagementId = "id" in route ? route.id : null;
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
      <Header />
      <div className={engagementId ? "lg:flex" : undefined}>
        {/* Inside an engagement, its steps are listed on the left in the order of the work. */}
        {engagementId && (
          <aside className="border-b border-slate-200 bg-white lg:sticky lg:top-12 lg:h-[calc(100vh-3rem)] lg:w-72 lg:shrink-0 lg:overflow-y-auto lg:border-r lg:border-b-0">
            <WorkflowNav route={route} id={engagementId} />
          </aside>
        )}
      <main
        id="main"
        tabIndex={-1}
        className={`min-w-0 flex-1 px-4 py-6 outline-none sm:px-6 ${engagementId ? "" : "mx-auto max-w-6xl"}`}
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
