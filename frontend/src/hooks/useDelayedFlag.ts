import { useEffect, useState } from "react";

/** False on mount, true after ``delayMs``. Mount it only while waiting. */
export function useDelayedFlag(delayMs: number): boolean {
  const [elapsed, setElapsed] = useState(false);
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setElapsed(true);
    }, delayMs);
    return () => {
      window.clearTimeout(timer);
    };
  }, [delayMs]);
  return elapsed;
}
