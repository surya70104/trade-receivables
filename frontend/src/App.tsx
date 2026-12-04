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

/** Who is working. Typed once; kept on this computer; not checked (there is no sign-in). */
function ActorBox({ dark }: { dark: boolean }) {
  const name = useActor();
  return (
    <label className={`flex items-center gap-2 text-sm ${dark ? "text-slate-300" : "text-slate-600"}`}>
      Who is working (your name, typed)
      <input
        className={`w-44 rounded-lg border px-2 py-1 text-sm ${dark ? "border-slate-600 bg-slate-800 text-white" : "border-slate-300 bg-white text-slate-900"}`}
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
    <header className="border-b border-slate-200 bg-white">
      <div className="flex flex-wrap items-center justify-between gap-3 px-8 py-3">
        <a href="#/" className="text-lg font-semibold hover:underline">
          Trade Receivables
        </a>
        <ActorBox dark={false} />
      </div>
    </header>
  );
}

/** The top bar of the first screen. */
function HomeHeader() {
  return (
    <header className="bg-slate-900 text-white shadow-md">
      <div className="flex flex-wrap items-center justify-between gap-3 px-8 py-3.5">
        <a href="#/" className="flex items-center gap-3 text-lg font-semibold tracking-tight">
          <span aria-hidden="true" className="grid size-9 place-items-center rounded-lg bg-green-300 text-green-950">
            <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor">
              <path d="M6 3h9l4 4v14H6z M9 12h7 M9 16h7 M9 8h3" strokeWidth="1.8" />
            </svg>
          </span>
          Trade Receivables
        </a>
        <ActorBox dark />
      </div>
    </header>
  );
}

export function App() {
  const route = useRoute();
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {route.name === "engagements" ? <HomeHeader /> : <Header />}
      {/* The screens use the whole width, with an even margin on both sides. */}
      <main className={`px-8 ${route.name === "engagements" ? "py-8" : "py-6"}`}>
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
  );
}
