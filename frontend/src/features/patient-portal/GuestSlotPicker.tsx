import { CalendarDays } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Button, Field } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import type { Slots } from "../scheduling/api";
import { bookingApi } from "./api";
import { formatCairoDateTime, formatCairoFee, pickLabel, portalCopy } from "./messages";
import { saveGuestSelection, type GuestSelection } from "./state";

export interface GuestSlotPickerProps {
  clinicId: string;
  branchId: string;
  serviceId: string;
  initialDate?: string;
  signedIn: boolean;
  onContinue: (selection: GuestSelection) => void;
}

function defaultCairoDate(): string {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Africa/Cairo",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());
  const y = parts.find((p) => p.type === "year")?.value ?? "2026";
  const m = parts.find((p) => p.type === "month")?.value ?? "12";
  const d = parts.find((p) => p.type === "day")?.value ?? "30";
  return `${y}-${m}-${d}`;
}

export function GuestSlotPicker({
  clinicId,
  branchId,
  serviceId,
  initialDate,
  signedIn,
  onContinue,
}: GuestSlotPickerProps) {
  const { locale } = useLocale();
  const copy = portalCopy(locale);
  const validInit = initialDate && /^\d{4}-\d{2}-\d{2}$/.test(initialDate) ? initialDate : defaultCairoDate();
  const [dateInput, setDateInput] = useState(validInit);
  const [activeDay, setActiveDay] = useState(validInit);
  const [slots, setSlots] = useState<Slots | null>(null);
  const [selectedId, setSelectedId] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(false);

  useEffect(() => {
    if (!clinicId || !branchId || !serviceId) {
      setLoading(false);
      return;
    }
    const controller = new AbortController();
    setLoading(true);
    setError(false);
    bookingApi
      .slots(clinicId, branchId, serviceId, activeDay, activeDay, locale, controller.signal)
      .then((res) => {
        setSlots(res);
        setSelectedId((prev) => (res.items.some((item) => item.id === prev) ? prev : res.items[0]?.id ?? ""));
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setSlots(null);
          setError(true);
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [clinicId, branchId, serviceId, activeDay, locale]);

  function handleDateSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setActiveDay(dateInput);
    const url = new URL(location.href);
    url.searchParams.set("date", dateInput);
    history.replaceState(null, "", url);
  }

  function handleContinue() {
    if (!slots) return;
    const chosen = slots.items.find((item) => item.id === selectedId);
    if (!chosen) return;
    const selection: GuestSelection = {
      clinicId,
      branchId,
      serviceId,
      slotId: chosen.id,
      day: activeDay,
      observedSlot: chosen,
      branchLabels: slots.branch_labels,
      doctorLabels: chosen.doctor_labels ?? slots.doctor_labels,
      serviceLabels: slots.service_labels,
    };
    saveGuestSelection(selection);
    onContinue(selection);
  }

  return (
    <section className="pp-card" aria-labelledby="pp-b01-h1">
      <div className="pp-header">
        <h1 id="pp-b01-h1">
          <CalendarDays size={22} aria-hidden="true" style={{ verticalAlign: "text-bottom", marginInlineEnd: "0.4rem" }} />
          {copy.pickTitle}
        </h1>
        <p className="pp-lead">{copy.pickLead}</p>
        {slots && (
          <p className="pp-lead">
            <bdi>{pickLabel(slots.branch_labels, locale)}</bdi> · <bdi>{pickLabel(slots.service_labels, locale)}</bdi>
          </p>
        )}
      </div>

      <form className="pp-filters" onSubmit={handleDateSubmit}>
        <Field label={copy.pickDate}>
          <input
            type="date"
            name="visit_date"
            value={dateInput}
            required
            onChange={(event) => setDateInput(event.target.value)}
          />
        </Field>
        <Button type="submit" variant="secondary">
          {copy.pickLoad}
        </Button>
      </form>

      {loading && <Feedback phase="loading" title={copy.loading} />}
      {!loading && error && <Feedback phase="error" title={copy.unavailable} />}
      {!loading && !error && slots && slots.items.length === 0 && (
        <Feedback phase="empty" title={copy.pickNoSlots} />
      )}

      {!loading && !error && slots && slots.items.length > 0 && (
        <div className="pp-stack">
          <fieldset className="bk-fieldset">
            <legend>{copy.pickChooseLegend}</legend>
            {slots.items.map((slot) => (
              <label key={slot.id} className="bk-radio">
                <input
                  type="radio"
                  name="guest_slot_id"
                  value={slot.id}
                  checked={selectedId === slot.id}
                  onChange={() => setSelectedId(slot.id)}
                />
                <span>
                  {formatCairoDateTime(slot.starts_at, locale)} ·{" "}
                  <strong>{formatCairoFee(slot.amount_minor, locale)}</strong>
                  {(slot.doctor_labels ?? slots.doctor_labels) && (
                    <> — <bdi>{pickLabel(slot.doctor_labels ?? slots.doctor_labels, locale)}</bdi></>
                  )}
                </span>
              </label>
            ))}
          </fieldset>

          {!signedIn && <Feedback phase="notice" title={copy.pickSignInHint} announce={false} />}

          <div className="pp-actions">
            <Button type="button" onClick={handleContinue} disabled={!selectedId}>
              {copy.pickContinue}
            </Button>
          </div>
        </div>
      )}
    </section>
  );
}
