// Who is working, as typed once at the top of the screen. There is no sign-in, so the app cannot
// check it. It is sent with every action that is kept in the audit log (decision DEC-41).
import { useSyncExternalStore } from "react";

import { ApiError } from "./api";

const KEY = "oak_actor";
const listeners = new Set<() => void>();

export function getActor(): string {
  try {
    return (window.localStorage.getItem(KEY) ?? "").trim();
  } catch {
    return "";
  }
}

export function setActor(name: string): void {
  try {
    window.localStorage.setItem(KEY, name.slice(0, 100));
  } catch {
    // A browser that refuses storage just forgets the name when the page closes.
  }
  listeners.forEach((listener) => listener());
}

/** The typed name, or a plain refusal that says where to type it. */
export function requireActor(): string {
  const name = getActor();
  if (!name) throw new ApiError("Type your name in the box at the top of the screen first.", null);
  return name;
}

export function useActor(): string {
  return useSyncExternalStore(
    (listener) => {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    getActor,
    () => "",
  );
}
