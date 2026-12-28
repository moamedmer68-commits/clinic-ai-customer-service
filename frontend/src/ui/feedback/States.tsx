import {
  AlertCircle, CheckCircle2, Clock3, Info, SearchX, ShieldAlert, WifiOff,
} from "lucide-react";
import type { ReactNode } from "react";
import "./states.css";

const presentation = {
  idle: { tone: "info", Icon: Info },
  loading: { tone: "info", Icon: Clock3 },
  ready: { tone: "info", Icon: Info },
  empty: { tone: "neutral", Icon: SearchX },
  error: { tone: "error", Icon: AlertCircle },
  offline: { tone: "warning", Icon: WifiOff },
  stale: { tone: "warning", Icon: Clock3 },
  denied: { tone: "neutral", Icon: ShieldAlert },
  expired: { tone: "neutral", Icon: Clock3 },
  notice: { tone: "info", Icon: Info },
  success: { tone: "success", Icon: CheckCircle2 },
  pending: { tone: "info", Icon: Clock3 },
  unknown: { tone: "warning", Icon: AlertCircle },
} as const;

export type FeedbackPhase = keyof typeof presentation;

interface FeedbackProps {
  phase: FeedbackPhase;
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  announce?: boolean;
}

export function Skeleton() {
  return (
    <div className="cd-skeleton" aria-hidden="true">
      <span />
      <span />
      <span />
    </div>
  );
}

export function Feedback({ phase, title, description, action, announce = true }: FeedbackProps) {
  const { tone, Icon } = presentation[phase];
  return (
    <div className="cd-feedback" data-state={phase} data-tone={tone}>
      <div className="cd-feedback-message" role={announce ? "status" : undefined} aria-atomic={announce || undefined}>
        <Icon size={20} strokeWidth={1.75} aria-hidden="true" />
        <div>
          <p className="cd-feedback-title">{title}</p>
          {description && <p className="cd-feedback-description">{description}</p>}
        </div>
      </div>
      {phase === "loading" && <div aria-busy="true"><Skeleton /></div>}
      {action && <div className="cd-feedback-action">{action}</div>}
    </div>
  );
}
