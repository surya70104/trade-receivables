// Loss allowance and related-party records. Money travels as text.
import { type PeriodKind, engagementPath, json, request } from "./api";
import { requireActor } from "./actor";

export type Category =
  | "holding"
  | "subsidiary"
  | "associate"
  | "joint_venture"
  | "key_management_personnel"
  | "other";

export const CATEGORY_NAME: Record<Category, string> = {
  holding: "Holding company",
  subsidiary: "Subsidiary",
  associate: "Associate",
  joint_venture: "Joint venture",
  key_management_personnel: "Key management personnel",
  other: "Other related party",
};

export interface Allowance {
  amount: string;
  basis: string;
  recorded_by: string;
  recorded_at: string;
}

export interface DisclosureYear {
  kind: PeriodKind;
  reporting_date: string;
  gross_receivables: string;
  credit_balances: string;
  allowance: Allowance | null;
  after_allowance: string | null;
  history: Allowance[];
}

export interface DisclosureCustomer {
  party_code: string;
  party_name: string | null;
  in_customer_list: boolean;
  uploaded_director_flag: "yes" | "no" | "not_given";
  net: string;
  record: {
    related_party: boolean;
    related_category: Category | null;
    director_interest: boolean;
    note: string;
    recorded_by: string;
    recorded_at: string;
  } | null;
}

export interface Disclosures {
  note: string;
  years: DisclosureYear[];
  customers: DisclosureCustomer[];
  totals: {
    related_party_net: string;
    director_interest_net: string;
    by_category: Record<string, string>;
    customers_without_record: number;
  };
}

export async function getDisclosures(id: string): Promise<Disclosures> {
  return (await request(`${engagementPath(id)}/disclosures`)) as Disclosures;
}

export async function saveLossAllowance(
  id: string,
  data: { year: PeriodKind; amount: string; basis: string },
): Promise<Disclosures> {
  const named = { ...data, recorded_by: requireActor() };
  return (await request(`${engagementPath(id)}/loss-allowance`, json("POST", named))) as Disclosures;
}

export async function savePartyDisclosure(
  id: string,
  data: {
    party_code: string;
    related_party: boolean;
    related_category: Category | null;
    director_interest: boolean;
    note: string;
  },
): Promise<Disclosures> {
  const named = { ...data, recorded_by: requireActor() };
  return (await request(
    `${engagementPath(id)}/party-disclosures`,
    json("POST", named),
  )) as Disclosures;
}
