import { Search, ShieldCheck, Users } from "lucide-react";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Button, Field, Phone } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import type { Locale } from "../../ui/locale/messages";
import { makeShiftApi, ShiftApiError, type BranchPatient } from "./api";
import { formatCairoDateTime, shiftCopy } from "./messages";
import { StatusBadge } from "./StatusBadge";

interface PatientDirectoryProps {
  clinicId: string;
  branchId: string;
  locale: Locale;
  onNavigate: (path: string) => void;
}

export function PatientDirectory({ clinicId, branchId, locale, onNavigate }: PatientDirectoryProps) {
  const copy = shiftCopy(locale);
  const api = makeShiftApi(clinicId, branchId);
  const [q, setQ] = useState("");
  const [phone, setPhone] = useState("");
  const [items, setItems] = useState<BranchPatient[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const runSearch = useCallback(
    async (queryText: string, phoneText: string, signal?: AbortSignal) => {
      setLoading(true);
      setError("");
      try {
        const res = await api.searchPatients(
          locale,
          { q: queryText || undefined, phone: phoneText || undefined },
          signal,
        );
        setItems(res.items);
      } catch (caught) {
        if (signal?.aborted) return;
        setError(caught instanceof ShiftApiError ? caught.message : copy.loading);
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [clinicId, branchId, locale],
  );

  useEffect(() => {
    const controller = new AbortController();
    void runSearch("", "", controller.signal);
    return () => controller.abort();
  }, [runSearch]);

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    void runSearch(q, phone);
  }

  return (
    <section className="cs-main" aria-labelledby="d06-heading">
      <header className="cs-page-head">
        <div>
          <h1 id="d06-heading">{copy.patients.title}</h1>
          <p className="cs-subtitle">{copy.patients.subtitle}</p>
        </div>
        <Button variant="primary" onClick={() => onNavigate("/work/book")}>
          {copy.today.newArrival}
        </Button>
      </header>

      <Feedback phase="notice" title={copy.patients.neverMergeBanner} announce={false} />

      <form className="cs-panel cs-toolbar" onSubmit={onSubmit}>
        <Field label={copy.patients.searchQuery}>
          <input type="search" value={q} onChange={(e) => setQ(e.target.value)} />
        </Field>
        <Field label={copy.patients.searchPhone}>
          <Phone value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+201005551234" />
        </Field>
        <div className="cs-actions">
          <Button type="submit" variant="secondary">
            <Search size={18} aria-hidden="true" />
            <span>{copy.patients.searchButton}</span>
          </Button>
        </div>
      </form>

      {error && <Feedback phase="error" title={error} />}
      {loading ? (
        <Feedback phase="loading" title={copy.loading} />
      ) : items.length === 0 ? (
        <Feedback phase="empty" title={copy.patients.emptyTitle} description={copy.patients.emptyDesc} />
      ) : (
        <div className="cs-queue-grid">
          {items.map((patient) => (
            <article key={patient.id} className="cs-panel">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "0.5rem" }}>
                <div>
                  <h2 style={{ fontSize: "1.05rem" }}>{patient.display_name}</h2>
                  <p className="cs-mono" style={{ margin: "0.2rem 0 0", fontSize: "0.8125rem", color: "var(--cd-muted)" }}>
                    <bdi dir="ltr">{patient.local_ref}</bdi>
                    {patient.phone && (
                      <>
                        {" · "}
                        <bdi dir="ltr">{patient.phone}</bdi>
                      </>
                    )}
                  </p>
                </div>
                <span className="cs-badge" data-tone={patient.status === "verified" ? "success" : "info"}>
                  {patient.status === "verified" ? <ShieldCheck size={14} aria-hidden="true" /> : <Users size={14} aria-hidden="true" />}
                  <span>{patient.status === "verified" ? copy.patients.verified : copy.patients.provisional}</span>
                </span>
              </div>
              <p style={{ margin: 0, fontSize: "0.875rem", color: "var(--cd-muted)" }}>
                {copy.patients.branchVisits(patient.branch_visit_count)}
              </p>
              {patient.recent_visits.length > 0 && (
                <ul className="cs-timeline">
                  {patient.recent_visits.map((v) => (
                    <li key={v.id}>
                      <div>
                        <bdi dir="ltr" className="cs-mono">{v.public_reference}</bdi>
                        <div style={{ fontSize: "0.8125rem", color: "var(--cd-muted)" }}>
                          {formatCairoDateTime(v.starts_at, locale)}
                        </div>
                      </div>
                      <div className="cs-actions">
                        <StatusBadge status={v.status} locale={locale} />
                        <Button variant="quiet" onClick={() => onNavigate(`/work/visits/${encodeURIComponent(v.id)}`)}>
                          {copy.today.openVisit}
                        </Button>
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </article>
          ))}
        </div>
      )}
    </section>
  );
}
