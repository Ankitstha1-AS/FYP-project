import { useCallback, useEffect, useRef } from "react";

/** Returns a function that calls `fn` once calls have stopped for `delayMs`. */
export function useDebouncedCallback<Args extends unknown[]>(
  fn: (...args: Args) => void,
  delayMs: number,
): (...args: Args) => void {
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const latestFn = useRef(fn);

  useEffect(() => {
    latestFn.current = fn;
  });
  useEffect(() => () => clearTimeout(timer.current), []);

  return useCallback(
    (...args: Args) => {
      clearTimeout(timer.current);
      timer.current = setTimeout(() => latestFn.current(...args), delayMs);
    },
    [delayMs],
  );
}
