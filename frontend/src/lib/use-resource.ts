"use client";

import { useCallback, useEffect, useState } from "react";

type State<T> =
  | { status: "loading" }
  | { status: "error"; message: string }
  | { status: "ready"; data: T };

export const errorMessage = (error: unknown) =>
  error instanceof Error ? error.message : "Something went wrong. Try again.";

/** Loads data once per `key`, and exposes retry and local update. */
export function useResource<T>(key: string, load: () => Promise<T>) {
  const [entry, setEntry] = useState<{ key: string; state: State<T> }>({
    key,
    state: { status: "loading" },
  });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    load().then(
      (data) => active && setEntry({ key, state: { status: "ready", data } }),
      (error) =>
        active && setEntry({ key, state: { status: "error", message: errorMessage(error) } }),
    );
    return () => {
      active = false;
    };
    // `load` is identified by `key`, so callers need not memoise it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, attempt]);

  const state: State<T> = entry.key === key ? entry.state : { status: "loading" };

  const retry = useCallback(() => {
    setEntry({ key, state: { status: "loading" } });
    setAttempt((n) => n + 1);
  }, [key]);
  const update = useCallback(
    (data: T) => setEntry({ key, state: { status: "ready", data } }),
    [key],
  );

  return { state, retry, update };
}
