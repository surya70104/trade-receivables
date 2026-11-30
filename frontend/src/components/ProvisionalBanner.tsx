// Marks figures that use a rule no chartered accountant has confirmed.
export function ProvisionalBanner({ what }: { what: string }) {
  return (
    <p className="rounded border border-amber-300 bg-amber-50 px-3 py-2 text-sm text-amber-900">
      <strong>Provisional: not confirmed by a CA.</strong> {what}
    </p>
  );
}
