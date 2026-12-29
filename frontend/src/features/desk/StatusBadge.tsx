import {
  AlertTriangle,
  BellRing,
  CheckCircle2,
  Clock3,
  Lock,
  Stethoscope,
  UserCheck,
  XCircle,
} from "lucide-react";
import type { Locale } from "../../ui/locale/messages";
import { shiftCopy } from "./messages";

const MAP: Record<string, { tone: string; Icon: typeof Clock3 }> = {
  held: { tone: "neutral", Icon: Clock3 },
  confirmed: { tone: "info", Icon: Clock3 },
  checked_in: { tone: "selected", Icon: UserCheck },
  in_service: { tone: "warning", Icon: Stethoscope },
  completed: { tone: "success", Icon: CheckCircle2 },
  cancelled: { tone: "error", Icon: XCircle },
  no_show: { tone: "error", Icon: AlertTriangle },
  expired: { tone: "neutral", Icon: Clock3 },
  rescheduled: { tone: "info", Icon: Clock3 },
  waiting: { tone: "selected", Icon: Clock3 },
  called: { tone: "warning", Icon: BellRing },
  serving: { tone: "selected", Icon: Stethoscope },
  done: { tone: "success", Icon: CheckCircle2 },
  left: { tone: "neutral", Icon: XCircle },
  issued: { tone: "warning", Icon: Clock3 },
  paid: { tone: "success", Icon: CheckCircle2 },
  void: { tone: "error", Icon: XCircle },
  captured: { tone: "success", Icon: CheckCircle2 },
  refunded: { tone: "warning", Icon: AlertTriangle },
  interim: { tone: "info", Icon: Clock3 },
  pending_approval: { tone: "warning", Icon: AlertTriangle },
  closed: { tone: "success", Icon: Lock },
};

export function StatusBadge({ status, locale }: { status: string; locale: Locale }) {
  const copy = shiftCopy(locale);
  const spec = MAP[status] ?? { tone: "neutral", Icon: Clock3 };
  const Icon = spec.Icon;
  return (
    <span className="cs-badge" data-tone={spec.tone}>
      <Icon size={15} strokeWidth={1.75} aria-hidden="true" />
      <span>{copy.statuses[status] ?? status}</span>
    </span>
  );
}
