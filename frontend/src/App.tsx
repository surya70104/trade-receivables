import { BillsPage } from "./pages/BillsPage";
import { ChecksPage } from "./pages/ChecksPage";
import { ConfirmationsPage } from "./pages/ConfirmationsPage";
import { CustomersPage } from "./pages/CustomersPage";
import { EngagementPage } from "./pages/EngagementPage";
import { EngagementsPage } from "./pages/EngagementsPage";
import { ExceptionsPage } from "./pages/ExceptionsPage";
import { OperationalAgeingPage } from "./pages/OperationalAgeingPage";
import { PaperPage } from "./pages/PaperPage";
import { ProceduresPage } from "./pages/ProceduresPage";
import { StatutoryAgeingPage } from "./pages/StatutoryAgeingPage";
import { useRoute } from "./router";

function Header() {
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-3 px-6 py-3">
        <a href="#/" className="text-lg font-semibold hover:underline">
          Trade Receivables
        </a>
      </div>
    </header>
  );
}

/** The top bar of the first screen. */
function HomeHeader() {
  return (
    <header className="bg-slate-900 text-white shadow-md">
      <div className="mx-auto flex max-w-6xl items-center px-6 py-3.5">
        <a href="#/" className="flex items-center gap-3 text-lg font-semibold tracking-tight">
          <span aria-hidden="true" className="grid size-9 place-items-center rounded-lg bg-green-300 text-green-950">
            <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor">
              <path d="M6 3h9l4 4v14H6z M9 12h7 M9 16h7 M9 8h3" strokeWidth="1.8" />
            </svg>
          </span>
          Trade Receivables
        </a>
      </div>
    </header>
  );
}

export function App() {
  const route = useRoute();
  // The tables need more room than the forms.
  const narrow = ["engagements", "engagement", "not-found"].includes(route.name);
  const width = narrow ? "max-w-4xl" : "max-w-7xl";
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {route.name === "engagements" ? <HomeHeader /> : <Header />}
      <main
        className={`mx-auto px-6 ${route.name === "engagements" ? "max-w-6xl py-8" : `${width} py-6`}`}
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
        {route.name === "paper" && <PaperPage key={route.id} id={route.id} />}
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
