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

export function App() {
  const route = useRoute();
  // The tables need more room than the forms.
  const narrow = ["engagements", "engagement", "not-found"].includes(route.name);
  const width = narrow ? "max-w-4xl" : "max-w-7xl";
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-3 px-6 py-3">
          <a href="#/" className="text-lg font-semibold hover:underline">
            Trade Receivables <span className="text-sm font-normal text-slate-500">OAK Audit</span>
          </a>
        </div>
        <p className="bg-amber-100 px-6 py-1.5 text-center text-sm text-amber-900">
          Test version without sign-in. Use only made-up or fully anonymised data.
        </p>
      </header>
      <main className={`mx-auto ${width} px-6 py-6`}>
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
