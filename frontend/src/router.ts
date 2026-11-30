// A hash router with no extra library, following the Working Paper Binder.
//   #/                    engagements
//   #/engagements/<id>    one engagement: years, book balances, template and upload
import { useEffect, useState } from "react";

export type Route =
  | { name: "engagements" }
  | { name: "engagement"; id: string }
  | { name: "not-found" };

export function parseRoute(hash: string): Route {
  const path = hash.replace(/^#/, "");
  if (path === "" || path === "/") return { name: "engagements" };
  // Only a well-formed id reaches a backend address.
  const found = /^\/engagements\/([0-9a-fA-F-]{36})$/.exec(path);
  if (found?.[1]) return { name: "engagement", id: found[1] };
  return { name: "not-found" };
}

export function href(route: Exclude<Route, { name: "not-found" }>): string {
  return route.name === "engagement" ? `#/engagements/${route.id}` : "#/";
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
