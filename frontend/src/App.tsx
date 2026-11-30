import { ConnectionStatus } from "./components/ConnectionStatus";
import { EngagementPage } from "./pages/EngagementPage";
import { EngagementsPage } from "./pages/EngagementsPage";
import { useRoute } from "./router";

export function App() {
  const route = useRoute();
  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-3 px-6 py-3">
          <a href="#/" className="text-lg font-semibold hover:underline">
            Trade Receivables <span className="text-sm font-normal text-slate-500">OAK Audit</span>
          </a>
          <ConnectionStatus />
        </div>
        <p className="bg-amber-100 px-6 py-1.5 text-center text-sm text-amber-900">
          Test version without sign-in. Use only made-up or fully anonymised data.
        </p>
      </header>
      <main className="mx-auto max-w-4xl px-6 py-6">
        {route.name === "engagements" && <EngagementsPage />}
        {/* The key clears forms and messages when a different engagement is opened. */}
        {route.name === "engagement" && <EngagementPage key={route.id} id={route.id} />}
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
