// Loss allowance, related-party and director-interest records. The auditor types what
// management's records show. The app calculates nothing here and decides no related-party matter.
import { useState } from "react";

import { ApiError, getEngagement } from "../api";
import { LoadFailed, TD, TH } from "../components/AgeingParts";
import { EngagementHeading } from "../components/EngagementHeading";
import { TextField, Tick } from "../components/Fields";
import { BUTTON, CARD, ErrorMessage, Loading } from "../components/Messages";
import { ProvisionalBanner } from "../components/ProvisionalBanner";
import {
  CATEGORY_NAME,
  type Category,
  type DisclosureCustomer,
  type DisclosureYear,
  getDisclosures,
  saveLossAllowance,
  savePartyDisclosure,
} from "../disclosuresApi";
import { YEAR_NAME, formatDate, formatMoney } from "../format";
import { useAction } from "../useAction";
import { useLoad } from "../useLoad";

function AllowanceForm({
  engagementId,
  year,
  onSaved,
}: {
  engagementId: string;
  year: DisclosureYear;
  onSaved: () => void;
}) {
  const [amount, setAmount] = useState("");
  const [basis, setBasis] = useState("");
  const action = useAction();
  const name = YEAR_NAME[year.kind];
  const save = () =>
    void action.run(async () => {
      if (!amount.trim() || !basis.trim()) {
        throw new ApiError("Type the amount and where it comes from.", null);
      }
      await saveLossAllowance(engagementId, { year: year.kind, amount: amount.trim(), basis: basis.trim() });
      setAmount("");
      setBasis("");
      onSaved();
    });
  return (
    <section className={`${CARD} space-y-2`} aria-label={`${name} loss allowance`}>
      <h2 className="text-lg font-medium">
        {name}, ended {formatDate(year.reporting_date)}
      </h2>
      <p className="text-sm">
        Positive bills {formatMoney(year.gross_receivables)}. Credit balances{" "}
        {formatMoney(year.credit_balances)}.
      </p>
      {year.allowance ? (
        <p className="text-sm">
          Loss allowance entered {formatMoney(year.allowance.amount)} by {year.allowance.recorded_by}.
          Positive bills after the allowance: {formatMoney(year.after_allowance ?? "0")}.
        </p>
      ) : (
        <p className="text-sm">No loss allowance is entered for this year.</p>
      )}
      <TextField
        id={`allowance-${year.kind}`}
        label={`${name} loss allowance (in rupees, from management's working)`}
        max={40}
        value={amount}
        onChange={setAmount}
      />
      <TextField
        id={`basis-${year.kind}`}
        label={`${name} source of the loss allowance`}
        max={2000}
        rows={2}
        value={basis}
        onChange={setBasis}
      />
      <button type="button" className={BUTTON} disabled={action.busy} onClick={save}>
        Save {name.toLowerCase()} loss allowance
      </button>
      <ErrorMessage error={action.error} />
      {year.history.length > 1 && (
        <ul aria-label={`${name} loss allowance history`} className="list-disc pl-5 text-sm">
          {year.history.map((row) => (
            <li key={row.recorded_at}>
              {formatMoney(row.amount)} by {row.recorded_by}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}

function PartyRow({
  engagementId,
  customer,
  onSaved,
}: {
  engagementId: string;
  customer: DisclosureCustomer;
  onSaved: () => void;
}) {
  const record = customer.record;
  const [related, setRelated] = useState(record?.related_party ?? false);
  const [category, setCategory] = useState<Category | "">(record?.related_category ?? "");
  const [director, setDirector] = useState(record?.director_interest ?? false);
  const [note, setNote] = useState(record?.note ?? "");
  const action = useAction();
  const code = customer.party_code;
  const save = () =>
    void action.run(async () => {
      if (related && category === "") throw new ApiError("Choose the kind of related party.", null);
      await savePartyDisclosure(engagementId, {
        party_code: code,
        related_party: related,
        related_category: related && category !== "" ? category : null,
        director_interest: director,
        note: note.trim(),
      });
      onSaved();
    });
  return (
    <li className={`${CARD} space-y-2`} aria-label={`Customer ${code}`}>
      <p className="text-sm font-medium">
        {code} {customer.party_name ?? ""} (net {formatMoney(customer.net)})
      </p>
      <p className="text-xs text-slate-600">
        Customer list says director related: {customer.uploaded_director_flag.replace("_", " ")}.{" "}
        {record ? `Recorded by ${record.recorded_by}.` : "Nothing recorded yet."}
      </p>
      <Tick checked={related} onChange={setRelated}>
        {code} is a related party
      </Tick>
      {related && (
        <label className="block text-sm">
          Kind of related party for {code}
          <select
            className="mt-1 block rounded border border-slate-300 px-2 py-1"
            value={category}
            onChange={(e) => setCategory(e.target.value as Category | "")}
          >
            <option value="">Choose</option>
            {(Object.keys(CATEGORY_NAME) as Category[]).map((key) => (
              <option key={key} value={key}>
                {CATEGORY_NAME[key]}
              </option>
            ))}
          </select>
        </label>
      )}
      <Tick checked={director} onChange={setDirector}>
        {code} is a director or officer, or a firm or company in which a director is interested
      </Tick>
      <TextField id={`note-${code}`} label={`Note for ${code}`} max={2000} value={note} onChange={setNote} />
      <button type="button" className={BUTTON} disabled={action.busy} onClick={save}>
        Save {code}
      </button>
      <ErrorMessage error={action.error} />
    </li>
  );
}

export function DisclosuresPage({ id }: { id: string }) {
  const [version, setVersion] = useState(0);
  const engagement = useLoad(id, () => getEngagement(id));
  const data = useLoad(`${id} ${version}`, () => getDisclosures(id));
  const again = () => setVersion((n) => n + 1);

  if (engagement.error !== null) {
    return <LoadFailed error={engagement.error} onRetry={engagement.retry} />;
  }
  if (!engagement.data) return <Loading what="the engagement" />;

  return (
    <div className="space-y-5">
      <EngagementHeading engagement={engagement.data} title="Loss allowance and related parties" />
      <ProvisionalBanner what="These records are typed by the auditor and not checked." />
      {data.error !== null && <LoadFailed error={data.error} onRetry={data.retry} />}
      {!data.data && data.error === null && <Loading what="the records" />}
      {data.data && (
        <>
          <p className="text-sm text-slate-600">{data.data.note}</p>
          {data.data.years.map((year) => (
            <AllowanceForm key={year.kind} engagementId={id} year={year} onSaved={again} />
          ))}
          <section className="space-y-2" aria-label="Related parties and director interest">
            <h2 className="text-lg font-medium">Related parties and director interest</h2>
            <table className="text-left text-sm" aria-label="Totals">
              <tbody>
                <tr>
                  <th className={TH}>Related parties, net</th>
                  <td className={TD}>{formatMoney(data.data.totals.related_party_net)}</td>
                </tr>
                <tr>
                  <th className={TH}>Director interest, net</th>
                  <td className={TD}>{formatMoney(data.data.totals.director_interest_net)}</td>
                </tr>
                <tr>
                  <th className={TH}>Customers with no record</th>
                  <td className={TD}>{data.data.totals.customers_without_record}</td>
                </tr>
              </tbody>
            </table>
            <ul className="space-y-2">
              {data.data.customers.map((customer) => (
                <PartyRow
                  key={`${customer.party_code}-${customer.record?.recorded_at ?? "none"}`}
                  engagementId={id}
                  customer={customer}
                  onSaved={again}
                />
              ))}
            </ul>
          </section>
        </>
      )}
    </div>
  );
}
