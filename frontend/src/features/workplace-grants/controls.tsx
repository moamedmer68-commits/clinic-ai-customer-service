import { useRef, useState } from "react";
import { Button } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import { WorkplaceError } from "./api";
import { workplaceCopy } from "./messages";

export function useCommand(onUnauthorized?: () => void) {
  const running = useRef(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);

  async function run(action: () => Promise<unknown>) {
    if (running.current) return;
    running.current = true;
    setBusy(true);
    setError(null);
    try {
      await action();
    } catch (problem) {
      if (problem instanceof WorkplaceError && problem.status === 401 && onUnauthorized) onUnauthorized();
      else setError(problem);
    } finally {
      running.current = false;
      setBusy(false);
    }
  }

  return { busy, error, run, reset: () => setError(null) };
}

export function WorkplaceProblem({ error, retry, signIn, login = false }: {
  error: unknown; retry?: () => void; signIn?: () => void; login?: boolean;
}) {
  const { locale } = useLocale();
  const copy = workplaceCopy(locale);
  if (!error) return null;
  const known = error instanceof WorkplaceError ? error : null;
  if (known?.code === "mfa_required" && signIn) {
    return <Feedback phase="denied" title={copy.readyToSignIn}
      action={<Button variant="secondary" onClick={signIn}>{copy.signInAgain}</Button>} />;
  }
  const presentation = {
    401: { phase: "expired", title: login ? copy.signInFailed : copy.readyToSignIn },
    403: { phase: "denied", title: copy.denied },
    404: { phase: "denied", title: copy.missing },
    409: { phase: "stale", title: copy.conflict },
    410: { phase: "expired", title: copy.expired },
    412: { phase: "stale", title: copy.stale },
    422: { phase: "error", title: copy.invalid },
    429: { phase: "error", title: copy.limited },
  } as const;
  const display = presentation[known?.status as keyof typeof presentation] ?? { phase: "unknown", title: copy.unavailable };
  return <Feedback {...display} action={retry && <Button variant="secondary" onClick={retry}>{copy.refresh}</Button>} />;
}
