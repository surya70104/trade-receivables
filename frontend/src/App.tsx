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
function ActorBox() {
  const name = useActor();
  return (
    <label className="flex items-center gap-2.5 text-sm text-slate-300">
      <span className="hidden sm:inline">Who is working (your name, typed)</span>
      <span className="sr-only sm:hidden">Who is working (your name, typed)</span>
      <span className="relative">
        <svg
          aria-hidden="true"
          viewBox="0 0 24 24"
          className="pointer-events-none absolute top-1/2 left-2.5 size-4 -translate-y-1/2 text-amber-300"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
        >
          <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2 M12 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8" />
        </svg>
        <input
          className="w-48 rounded-full border border-white/15 bg-white/10 py-1.5 pr-3 pl-8 text-sm text-white placeholder:text-slate-400 hover:border-white/30 focus:border-amber-300 focus:bg-white/15 focus:outline-none"
          placeholder="Your name"
          maxLength={100}
          autoComplete="off"
          value={name}
          onChange={(e) => setActor(e.target.value)}
        />
      </span>
    </label>
  );
}

/** The mark: a ledger page with an oak leaf. */
function Mark() {
  return (
    <span aria-hidden="true" className="seal grid size-10 place-items-center rounded-xl">
      <svg viewBox="0 0 24 24" className="size-6" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
        <path d="M12 21V10 M12 21c-4.5 0-7.5-3-7.5-7 1.5.5 2.5 0 2.5-1.5S5.5 9 6.5 7.5C8 8 9 7.5 9 6s1-3 3-3c2 0 3 1.5 3 3s1 2 2.5 1.5c1 1.5-.5 2.5-.5 4s1 2 2.5 1.5c0 4-3 7-7.5 7z M12 14l-2.5-2 M12 17l3-2.5" />
      </svg>
    </span>
  );
}

function Header() {
  return (
    <header className="ledger-band sticky top-0 z-10 shadow-lg">
      <div className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-8">
        <a href="#/" aria-label="Trade Receivables" className="group flex items-center gap-3 rounded-xl">
          <Mark />
          <span className="leading-tight">
            <span className="block font-display text-xl font-semibold tracking-tight text-white">
              Trade Receivables
            </span>
            <span className="block text-[0.68rem] font-semibold tracking-[0.2em] text-amber-300/90 uppercase">
              Audit working papers
            </span>
          </span>
        </a>
        <ActorBox />
      </div>
    </header>
  );
}

export function App() {
  const route = useRoute();
  return (
    <div className="min-h-screen text-slate-900">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-lg focus:bg-amber-300 focus:px-3 focus:py-2 focus:text-slate-950"
        onClick={(e) => {
          e.preventDefault();
          document.getElementById("main")?.focus();
        }}
      >
        Skip to the screen
      </a>
      <Header />
      {/* The screens use the whole width, with an even margin on both sides. */}
      <main id="main" tabIndex={-1} className="mx-auto max-w-[1600px] px-4 py-8 outline-none sm:px-8">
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
