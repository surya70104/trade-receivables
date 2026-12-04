// A hash router with no extra library, following the Working Paper Binder.
//   #/                                  engagements
//   #/engagements/<id>                  one engagement
//   #/engagements/<id>/bills            its bills   (?year=prior&customer=C001&page=2)
//   #/engagements/<id>/customers        its customer summary   (?page=2)
//   #/engagements/<id>/operational-ageing   age from bill date   (?year=prior&page=2)
//   #/engagements/<id>/schedule-iii         Schedule III tables  (?year=prior)
//   #/engagements/<id>/exceptions       flags and responses  (?year=prior&code=E03&page=2)
//   #/engagements/<id>/checks           tie-out checks
//   #/engagements/<id>/confirmations    SA 505 tracking  (?show=needs_work&page=2)
//   #/engagements/<id>/procedures       procedure cards and evidence
//   #/engagements/<id>/paper            working paper, sign-off and PDF
//   #/engagements/<id>/disclosures      loss allowance, related parties, director interest
//   #/engagements/<id>/section/<key>    a planning or completion section (acceptance, ...)
// Filters live in the address, so the browser's Back button returns to the same view.
import { useEffect, useState } from "react";

import type { ConfirmationShow, PeriodKind } from "./api";
import { SECTION_KEYS, type SectionKey } from "./sectionsApi";

export type Route =
  | { name: "engagements" }
  | { name: "engagement"; id: string }
  | { name: "bills"; id: string; year: PeriodKind; customer: string | null; page: number }
  | { name: "customers"; id: string; page: number }
  | { name: "operational-ageing"; id: string; year: PeriodKind; page: number }
  | { name: "schedule-iii"; id: string; year: PeriodKind }
  // year null means both years; code null means every type of flag.
  | { name: "exceptions"; id: string; year: PeriodKind | null; code: string | null; page: number }
  | { name: "checks"; id: string }
  | { name: "procedures"; id: string }
  | { name: "paper"; id: string }
  | { name: "disclosures"; id: string }
  | { name: "section"; id: string; key: SectionKey }
  | { name: "confirmations"; id: string; show: ConfirmationShow; page: number }
  | { name: "not-found" };

const MAX_CODE = 200;
const MAX_PAGE = 10_000;

function pageNumber(value: string | null): number {
  const page = Number(value);
  return Number.isInteger(page) && page >= 1 && page <= MAX_PAGE ? page : 1;
}

export function parseRoute(hash: string): Route {
  const [path = "", query = ""] = hash.replace(/^#/, "").split(/\?(.*)/s);
  if (path === "" || path === "/") return { name: "engagements" };
  const part = /^\/engagements\/([0-9a-fA-F-]{36})\/section\/([a-z_]{1,40})$/.exec(path);
  if (part?.[1] && part[2]) {
    const key = SECTION_KEYS.find((k) => k === part[2]);
    return key ? { name: "section", id: part[1], key } : { name: "not-found" };
  }
  // Only a well-formed id reaches a backend address.
  const found =
    /^\/engagements\/([0-9a-fA-F-]{36})(\/bills|\/customers|\/operational-ageing|\/schedule-iii|\/exceptions|\/checks|\/confirmations|\/procedures|\/paper|\/disclosures)?$/.exec(
      path,
    );
  const id = found?.[1];
  if (!id) return { name: "not-found" };
  const values = new URLSearchParams(query);
  const page = pageNumber(values.get("page"));
  const year: PeriodKind = values.get("year") === "prior" ? "prior" : "current";
  if (found[2] === "/customers") return { name: "customers", id, page };
  if (found[2] === "/operational-ageing") return { name: "operational-ageing", id, year, page };
  if (found[2] === "/schedule-iii") return { name: "schedule-iii", id, year };
  if (found[2] === "/checks") return { name: "checks", id };
  if (found[2] === "/procedures") return { name: "procedures", id };
  if (found[2] === "/paper") return { name: "paper", id };
  if (found[2] === "/disclosures") return { name: "disclosures", id };
  if (found[2] === "/confirmations") {
    const wanted = values.get("show");
    const show = wanted === "selected" || wanted === "needs_work" ? wanted : "all";
    return { name: "confirmations", id, show, page };
  }
  if (found[2] === "/exceptions") {
    const chosen = values.get("year");
    const code = values.get("code") ?? "";
    return {
      name: "exceptions",
      id,
      year: chosen === "current" || chosen === "prior" ? chosen : null,
      code: /^E(0[1-9]|1[01])$/.test(code) ? code : null,
      page,
    };
  }
  if (found[2] === "/bills") {
    const code = values.get("customer")?.trim() ?? "";
    return {
      name: "bills",
      id,
      year,
      customer: code && code.length <= MAX_CODE && !code.includes("\u0000") ? code : null,
      page,
    };
  }
  return { name: "engagement", id };
}

export function href(route: Exclude<Route, { name: "not-found" }>): string {
  if (route.name === "engagements") return "#/";
  const base = `#/engagements/${route.id}`;
  if (route.name === "engagement") return base;
  if (route.name === "section") return `${base}/section/${route.key}`;
  const values = new URLSearchParams();
  if (route.name === "confirmations" && route.show !== "all") values.set("show", route.show);
  if (route.name === "exceptions") {
    if (route.year) values.set("year", route.year);
    if (route.code) values.set("code", route.code);
  } else if ("year" in route && route.year === "prior") values.set("year", "prior");
  if (route.name === "bills" && route.customer) values.set("customer", route.customer);
  if ("page" in route && route.page > 1) values.set("page", String(route.page));
  const query = values.toString();
  return `${base}/${route.name}${query ? `?${query}` : ""}`;
}

export function useRoute(): Route {
  const [route, setRoute] = useState<Route>(() => parseRoute(window.location.hash));
  useEffect(() => {
    const onChange = () => setRoute(parseRoute(window.location.hash));
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);
  return route;
}
