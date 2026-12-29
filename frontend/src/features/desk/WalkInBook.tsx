import { CheckCircle2, PhoneCall, Search, UserPlus } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Button, Field, Phone, Select } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import type { Locale } from "../../ui/locale/messages";
import {
  makeShiftApi,
  newIdempotencyKey,
  ShiftApiError,
  type BranchPatient,
  type PublicSlotOption,
  type ShiftCapabilities,
} from "./api";
import { formatCairoDateTime, formatEgp, shiftCopy } from "./messages";

interface WalkInBookProps {
  clinicId: string;
  branchId: string;
  csrf: string;
  locale: Locale;
  capabilities: ShiftCapabilities | null;
  onNavigate: (path: string) => void;
}

export function WalkInBook({ clinicId, branchId, csrf, locale, capabilities, onNavigate }: WalkInBookProps) {
  const copy = shiftCopy(locale);
  const api = makeShiftApi(clinicId, branchId);
  const canCreateProvisional = capabilities?.can_provisional_register ?? true;

  const [lookupPhone, setLookupPhone] = useState("");
  const [matches, setMatches] = useState<BranchPatient[]>([]);
  const [searched, setSearched] = useState(false);
  const [selectedPatient, setSelectedPatient] = useState<BranchPatient | null>(null);

  const [newName, setNewName] = useState("");
  const [newPhone, setNewPhone] = useState("");
  const [source, setSource] = useState<"phone" | "walk_in">("phone");

  const [slots, setSlots] = useState<PublicSlotOption[]>([]);
  const [slotId, setSlotId] = useState("");
  const [readBackAgreed, setReadBackAgreed] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [createdRef, setCreatedRef] = useState("");

  useEffect(() => {
    void api
      .listSlots(locale)
      .then((data) => {
        setSlots(data.slots ?? []);
        if (data.slots?.length) setSlotId(data.slots[0].id);
      })
      .catch(() => setSlots([]));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clinicId, branchId, locale]);

  async function handleLookup(event: FormEvent) {
    event.preventDefault();
    setError("");
    setSelectedPatient(null);
    try {
      const res = await api.searchPatients(locale, { phone: lookupPhone || undefined });
      setMatches(res.items);
      setSearched(true);
      if (lookupPhone && !newPhone) setNewPhone(lookupPhone);
    } catch (caught) {
      setError(caught instanceof ShiftApiError ? caught.message : copy.loading);
    }
  }

  async function handleConfirm(event: FormEvent) {
    event.preventDefault();
    if (busy || !readBackAgreed) return;
    const chosenSlot = slots.find((s) => s.id === slotId);
    if (!chosenSlot) {
      setError(copy.book.slotLabel);
      return;
    }
    setBusy(true);
    setError("");
    try {
      let clinicPatientId = selectedPatient?.id;
      if (!clinicPatientId) {
        if (!canCreateProvisional) {
          setError(copy.book.doctorBlockedTitle);
          setBusy(false);
          return;
        }
        const reg = await api.registerProvisionalPatient(
          locale,
          { display_name: newName.trim(), phone: newPhone.trim() || undefined },
          csrf,
          newIdempotencyKey("reg_patient"),
        );
        clinicPatientId = reg.receipt.id;
      }
      const booked = await api.createBooking(
        locale,
        {
          slot_id: chosenSlot.id,
          doctor_id: chosenSlot.doctor_id,
          service_id: chosenSlot.service_id,
          expected_slot_version: chosenSlot.schedule_revision,
          expected_starts_at: chosenSlot.starts_at,
          expected_pricing_id: chosenSlot.pricing_id,
          expected_price_version: chosenSlot.price_version,
          expected_amount_minor: chosenSlot.amount_minor,
          expected_currency: chosenSlot.currency,
          expected_policy_version: chosenSlot.policy_version,
          agreed_to_terms: true,
          source,
          clinic_patient_id: clinicPatientId,
        },
        csrf,
        newIdempotencyKey("book_shift"),
      );
      setCreatedRef(booked.receipt.public_reference);
    } catch (caught) {
      setError(caught instanceof ShiftApiError ? caught.message : copy.loading);
    } finally {
      setBusy(false);
    }
  }

  const chosenSlot = slots.find((s) => s.id === slotId);

  return (
    <section className="cs-main" aria-labelledby="r02-heading">
      <header className="cs-page-head">
        <div>
          <h1 id="r02-heading">{copy.book.title}</h1>
          <p className="cs-subtitle">{copy.book.subtitle}</p>
        </div>
        <Button variant="secondary" onClick={() => onNavigate("/work/today")}>
          {copy.backToDesk}
        </Button>
      </header>

      {!canCreateProvisional && (
        <Feedback
          phase="denied"
          title={copy.book.doctorBlockedTitle}
          description={copy.book.doctorBlockedDesc}
        />
      )}

      {error && <Feedback phase="error" title={error} />}
      {createdRef && (
        <Feedback
          phase="success"
          title={copy.book.createdSuccess(createdRef)}
          action={
            <Button variant="primary" onClick={() => onNavigate("/work/today")}>
              {copy.backToDesk}
            </Button>
          }
        />
      )}

      <div className="cs-split">
        <div className="cs-panel">
          <h2>
            <PhoneCall size={18} aria-hidden="true" style={{ verticalAlign: "middle", marginInlineEnd: "0.4rem" }} />
            {copy.book.lookupPhone}
          </h2>
          <form className="cs-toolbar" onSubmit={handleLookup}>
            <Field label={copy.book.lookupPhone}>
              <Phone value={lookupPhone} onChange={(e) => setLookupPhone(e.target.value)} placeholder="+201005551234" />
            </Field>
            <Button type="submit" variant="secondary">
              <Search size={18} aria-hidden="true" />
              <span>{copy.book.lookupAction}</span>
            </Button>
          </form>

          {searched && matches.length > 0 && (
            <div style={{ display: "grid", gap: "0.5rem" }}>
              <Feedback phase="notice" title={copy.book.distinctMatches(matches.length)} announce={false} />
              {matches.map((p) => {
                const picked = selectedPatient?.id === p.id;
                return (
                  <div
                    key={p.id}
                    className="cs-panel"
                    style={{
                      padding: "0.75rem",
                      borderColor: picked ? "var(--cd-action)" : "var(--cd-rule)",
                      background: picked ? "var(--cd-selected)" : "var(--cd-surface)",
                    }}
                  >
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
                      <div>
                        <strong>{p.display_name}</strong>
                        <div className="cs-mono" style={{ fontSize: "0.8125rem", color: "var(--cd-muted)" }}>
                          <bdi dir="ltr">{p.local_ref}</bdi>
                          {p.phone && (
                            <>
                              {" · "}
                              <bdi dir="ltr">{p.phone}</bdi>
                            </>
                          )}
                        </div>
                      </div>
                      <Button
                        variant={picked ? "primary" : "secondary"}
                        onClick={() => setSelectedPatient(picked ? null : p)}
                      >
                        <CheckCircle2 size={16} aria-hidden="true" />
                        <span>{copy.book.useExisting}</span>
                      </Button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}

          {canCreateProvisional && !selectedPatient && (
            <div style={{ display: "grid", gap: "0.75rem", borderBlockStart: "1px solid var(--cd-rule)", paddingBlockStart: "0.85rem" }}>
              <h3>
                <UserPlus size={18} aria-hidden="true" style={{ verticalAlign: "middle", marginInlineEnd: "0.4rem" }} />
                {copy.book.createNewTitle}
              </h3>
              <Field label={copy.book.displayName}>
                <input type="text" required value={newName} onChange={(e) => setNewName(e.target.value)} />
              </Field>
              <Field label={copy.book.phone}>
                <Phone value={newPhone} onChange={(e) => setNewPhone(e.target.value)} placeholder="+201005551234" />
              </Field>
            </div>
          )}
        </div>

        <form className="cs-panel" onSubmit={handleConfirm}>
          <h2>{copy.book.readBackTitle}</h2>
          <Field label={copy.book.source}>
            <Select value={source} onChange={(e) => setSource(e.target.value as "phone" | "walk_in")}>
              <option value="phone">{copy.sources.phone}</option>
              <option value="walk_in">{copy.sources.walk_in}</option>
            </Select>
          </Field>

          <Field label={copy.book.slotLabel}>
            <Select value={slotId} onChange={(e) => setSlotId(e.target.value)}>
              {slots.map((s) => (
                <option key={s.id} value={s.id}>
                  {formatCairoDateTime(s.starts_at, locale)} — {formatEgp(s.amount_minor, locale, s.currency)}
                </option>
              ))}
            </Select>
          </Field>

          {chosenSlot && (
            <dl className="cs-dl">
              <div>
                <dt>{copy.today.colPatient}</dt>
                <dd>{selectedPatient?.display_name || newName || "—"}</dd>
              </div>
              <div>
                <dt>{copy.today.colTime}</dt>
                <dd>{formatCairoDateTime(chosenSlot.starts_at, locale)}</dd>
              </div>
              <div>
                <dt>{copy.cash.amountDue}</dt>
                <dd>{formatEgp(chosenSlot.amount_minor, locale, chosenSlot.currency)}</dd>
              </div>
            </dl>
          )}

          <label style={{ display: "flex", gap: "0.5rem", alignItems: "flex-start", cursor: "pointer" }}>
            <input
              type="checkbox"
              checked={readBackAgreed}
              onChange={(e) => setReadBackAgreed(e.target.checked)}
              style={{ marginTop: "0.25rem", inlineSize: "1.25rem", blockSize: "1.25rem" }}
            />
            <span>{copy.book.readBackCheckbox}</span>
          </label>

          <div className="cs-actions">
            <Button
              type="submit"
              variant="primary"
              busy={busy}
              busyLabel={copy.book.bookingBusy}
              disabled={!readBackAgreed || !chosenSlot || (!selectedPatient && (!canCreateProvisional || !newName.trim()))}
            >
              {copy.book.confirmBook}
            </Button>
          </div>
        </form>
      </div>
    </section>
  );
}
