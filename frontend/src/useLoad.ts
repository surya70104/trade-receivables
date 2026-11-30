// Loads data for a screen. When what is wanted changes (another year, customer or page), the
// old figures are removed at once and a late answer to the old request is ignored, so one
// view's figures are never shown under another view's heading.
import { useCallback, useEffect, useState } from "react";

interface State<T> {
  key: string;
  data: T | null;
  error: unknown;
}

export function useLoad<T>(key: string, load: () => Promise<T>) {
  const [state, setState] = useState<State<T>>({ key, data: null, error: null });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let wanted = true;
    setState({ key, data: null, error: null });
    load().then(
      (data) => wanted && setState({ key, data, error: null }),
      (error: unknown) => wanted && setState({ key, data: null, error }),
    );
    return () => {
      wanted = false;
    };
    // `key` names everything `load` depends on.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, attempt]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  const current = state.key === key;
  return {
    data: current ? state.data : null,
    error: current ? state.error : null,
    retry,
  };
}
