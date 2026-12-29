import {
  AlertTriangle,
  CheckCircle2,
  Clock3,
  Eye,
  Lock,
  MailWarning,
  ShieldCheck,
  Slash,
  XCircle,
} from "lucide-react";
import type { Locale } from "../../ui/locale/messages";
import { supportCopy } from "./messages";

const SPEC: Record<string, { tone: string; Icon: typeof Clock3 }> = {
  pending: { tone: "info", Icon: Clock3 },
  saved: { tone: "info", Icon: ShieldCheck },
  acknowledged: { tone: "selected", Icon: CheckCircle2 },
  resolved: { tone: "success", Icon: CheckCircle2 },
  cancelled: { tone: "neutral", Icon: XCircle },
  queued: { tone: "info", Icon: Clock3 },
  delivered: { tone: "success", Icon: CheckCircle2 },
  failed: { tone: "error", Icon: MailWarning },
  exhausted: { tone: "error", Icon: AlertTriangle },
  skipped: { tone: "neutral", Icon: Slash },
  urgent: { tone: "error", Icon: AlertTriangle },
  routine: { tone: "neutral", Icon: Clock3 },
  operational: { tone: "success", Icon: CheckCircle2 },
  degraded: { tone: "error", Icon: AlertTriangle },
  warning: { tone: "warning", Icon: AlertTriangle },
  masked: { tone: "warning", Icon: Lock },
  granted: { tone: "selected", Icon: Eye },
  overdue: { tone: "error", Icon: AlertTriangle },
};

export function StatusBadge({ status, locale }: { status: string; locale: Locale }) {
  const copy = supportCopy(locale);
  const spec = SPEC[status] ?? { tone: "neutral", Icon: Clock3 };
  const Icon = spec.Icon;
  return (
    <span className="sg-badge" data-tone={spec.tone}>
      <Icon size={15} strokeWidth={1.75} aria-hidden="true" />
      <span>{copy.statuses[status] ?? status}</span>
    </span>
  );
}
