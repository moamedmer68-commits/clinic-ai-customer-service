import { useCallback, useEffect, useRef, useState } from "react";
import { UpdatesError } from "./api";

export function useSnapshot<T>(load: (signal: AbortSignal) => Promise<T>, poll = false) {
  const [data, setData] = useState<T | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "stale" | "denied">("loading");
  const active = useRef<AbortController>();
  const last = useRef(0);
  const refresh = useCallback(() => {
    active.current?.abort();
    const controller = new AbortController();
    active.current = controller;
    load(controller.signal).then((payload) => {
      if (controller.signal.aborted) return;
      last.current = Date.now();
      setData(payload);
      setState("ready");
    }).catch((error: unknown) => {
      if (controller.signal.aborted) return;
      if (error instanceof UpdatesError && [401, 403, 404].includes(error.status)) {
        setData(null);
        setState("denied");
      } else {
        setData(null);
        setState("stale");
      }
    });
  }, [load]);

  useEffect(() => {
    setData(null);
    setState("loading");
    refresh();
    const timer = poll ? window.setInterval(() => {
      if (document.visibilityState === "visible") refresh();
    }, 5000) : undefined;
    const cutoff = poll ? window.setInterval(() => {
      if (last.current && Date.now() - last.current >= 20000) {
        setData(null);
        setState((current) => current === "ready" ? "stale" : current);
      }
    }, 1000) : undefined;
    const onVisible = () => {
      if (document.visibilityState === "visible") refresh();
      else {
        active.current?.abort();
        setData(null);
        setState("loading");
      }
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      active.current?.abort();
      window.clearInterval(timer);
      window.clearInterval(cutoff);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [poll, refresh]);
  return { data, state, refresh, setData };
}
