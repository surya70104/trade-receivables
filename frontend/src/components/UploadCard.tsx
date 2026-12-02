// Download the template, upload a filled file, and see what was saved or why it was refused.
import { type FormEvent, useRef, useState } from "react";

import { TEMPLATE_URL, type UploadResult, uploadFile } from "../api";
import { YEAR_NAME, formatMoney } from "../format";
import { useAction } from "../useAction";
import { BUTTON, BUTTON_PLAIN, PANEL, ErrorMessage, Success } from "./Messages";

function Result({ result }: { result: UploadResult }) {
  return (
    <Success>
      <p className="font-medium">{result.file_name} was saved.</p>
      <ul className="mt-1 list-disc pl-5 text-sm">
        <li>Bills saved: {result.bills}</li>
        <li>Customers saved: {result.customers}</li>
        <li>Bills whose customer code is not in the customer list: {result.bills_not_in_customer_list}</li>
        <li>Bills without a bill date: {result.undated_bills}</li>
        {result.totals.map((total) => (
          <li key={total.kind}>
            {YEAR_NAME[total.kind]}: {total.bills} {total.bills === 1 ? "bill" : "bills"}, net{" "}
            {formatMoney(total.amount)}
          </li>
        ))}
      </ul>
      <p className="mt-2 text-sm">
        This summary is shown only now. The saved data stays after you leave the page.
      </p>
    </Success>
  );
}

export function UploadCard({
  engagementId,
  uploadedFileName = null,
}: {
  engagementId: string;
  uploadedFileName?: string | null;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<UploadResult | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const { run, busy, error } = useAction();

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    if (!file) return;
    setResult(null);
    await run(async () => {
      setResult(await uploadFile(engagementId, file));
    });
    // A corrected file must be chosen again, so an old copy is never sent by mistake.
    setFile(null);
    if (input.current) input.current.value = "";
  };

  // A file is saved: show its name, as the filled template that was loaded. An engagement
  // accepts only one upload, so there is nothing more to choose.
  const loaded = result?.file_name ?? uploadedFileName;
  if (loaded) {
    return (
      <section className={PANEL} aria-labelledby="upload-heading">
        <h2 id="upload-heading" className="text-lg font-medium">
          Bills and customers
        </h2>
        <p className="mt-2 text-sm">
          Filled template (.xlsx): <strong>{loaded}</strong>{" "}
          <span className="rounded-full bg-green-100 px-2 py-0.5 text-xs font-semibold text-green-900">
            Loaded
          </span>
        </p>
        <p className="mt-1 text-sm text-slate-600">
          The bills and customers are saved. An engagement accepts only one upload.
        </p>
        {result && <div className="mt-3"><Result result={result} /></div>}
      </section>
    );
  }

  return (
    <section className={PANEL} aria-labelledby="upload-heading">
      <h2 id="upload-heading" className="text-lg font-medium">
        Bills and customers
      </h2>
      <ol className="mt-2 list-decimal space-y-1 pl-5 text-sm text-slate-700">
        <li>Download the template and fill in the Bills and Customers sheets.</li>
        <li>Choose the filled file and press Upload.</li>
      </ol>
      <p className="mt-1 text-sm text-slate-600">
        An engagement accepts one successful upload. If any row has an error, nothing is saved.
      </p>
      <a href={TEMPLATE_URL} download className={`${BUTTON_PLAIN} mt-3 inline-block`}>
        Download Excel template
      </a>
      <form onSubmit={(e) => void submit(e)} className="mt-3 flex flex-wrap items-end gap-3">
        <div>
          <label htmlFor="upload-file" className="block text-sm">
            Filled template (.xlsx)
          </label>
          <input
            ref={input}
            id="upload-file"
            type="file"
            accept=".xlsx"
            className="mt-1 block text-sm"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)}
          />
        </div>
        <button type="submit" className={BUTTON} disabled={busy || !file}>
          {busy ? "Uploading…" : "Upload"}
        </button>
      </form>
      <div className="mt-3 space-y-3">
        <ErrorMessage error={error} />
        {result && <Result result={result} />}
      </div>
    </section>
  );
}
