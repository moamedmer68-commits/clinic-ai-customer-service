import { useState, type FormEvent } from "react";
import { Button, Field, Phone, Select } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import type { Locale } from "../../ui/locale/messages";
import { portalApi, PortalApiError, type PatientProfile } from "./api";
import { portalCopy } from "./messages";

export interface ProfileProps {
  profile: PatientProfile;
  csrf: string;
  returnPath?: string;
  onUpdated: (profile: PatientProfile, localeChanged?: Locale) => void;
  onReturn?: () => void;
}

export function Profile({ profile, csrf, returnPath, onUpdated, onReturn }: ProfileProps) {
  const { locale } = useLocale();
  const copy = portalCopy(locale);

  const [displayName, setDisplayName] = useState(profile.user.display_name);
  const [phone, setPhone] = useState(profile.user.phone ?? "");
  const [prefLocale, setPrefLocale] = useState<Locale>(profile.user.locale);
  const [birthDate, setBirthDate] = useState(profile.patient?.birth_date ?? "");
  const [version, setVersion] = useState(profile.user.version);
  const [busy, setBusy] = useState(false);
  const [phase, setPhase] = useState<"idle" | "saved" | "stale" | "error">("idle");
  const [errorMsg, setErrorMsg] = useState("");

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || !displayName.trim()) return;
    setBusy(true);
    setPhase("idle");
    setErrorMsg("");
    try {
      const updated = await portalApi.updateProfile(
        {
          display_name: displayName.trim(),
          phone: phone.trim() || null,
          locale: prefLocale,
          birth_date: birthDate || null,
        },
        version,
        csrf,
        locale,
      );
      setVersion(updated.user.version);
      setPhase("saved");
      onUpdated(updated, prefLocale !== locale ? prefLocale : undefined);
    } catch (caught) {
      if (caught instanceof PortalApiError && caught.status === 412) {
        try {
          const fresh = await portalApi.me(locale);
          setDisplayName(fresh.user.display_name);
          setPhone(fresh.user.phone ?? "");
          setPrefLocale(fresh.user.locale);
          setBirthDate(fresh.patient?.birth_date ?? "");
          setVersion(fresh.user.version);
          onUpdated(fresh);
        } catch {
          // Ignore reload fallback error.
        }
        setPhase("stale");
      } else {
        setErrorMsg(caught instanceof PortalApiError ? caught.message : copy.unavailable);
        setPhase("error");
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="pp-card" aria-labelledby="pp-p03-h1">
      <div className="pp-header">
        <h1 id="pp-p03-h1">{copy.profileTitle}</h1>
        <p className="pp-lead">{copy.profileLead}</p>
      </div>

      {phase === "saved" && <Feedback phase="success" title={copy.profileSaved} />}
      {phase === "stale" && <Feedback phase="stale" title={copy.profileStale} />}
      {phase === "error" && <Feedback phase="error" title={errorMsg || copy.unavailable} />}

      <form className="bk-form cd-form" onSubmit={handleSubmit}>
        <Field label={copy.verifiedEmail} hint={copy.verifiedEmailNote}>
          <input type="email" value={profile.user.email} readOnly dir="ltr" aria-readonly="true" />
        </Field>

        <Field label={copy.authName}>
          <input
            name="display_name"
            type="text"
            autoComplete="name"
            required
            value={displayName}
            onChange={(event) => setDisplayName(event.target.value)}
          />
        </Field>

        <Field label={copy.authPhone}>
          <Phone name="phone" value={phone} onChange={(event) => setPhone(event.target.value)} />
        </Field>

        <Field label={copy.birthDate}>
          <input
            name="birth_date"
            type="date"
            value={birthDate}
            onChange={(event) => setBirthDate(event.target.value)}
          />
        </Field>

        <Field label={copy.preferredLanguage}>
          <Select
            name="locale"
            value={prefLocale}
            onChange={(event) => setPrefLocale(event.target.value as Locale)}
          >
            <option value="ar-EG">العربية (مصر)</option>
            <option value="en-EG">English (Egypt)</option>
          </Select>
        </Field>

        <div className="pp-actions">
          <Button type="submit" disabled={busy}>
            {busy ? copy.saving : copy.saveProfile}
          </Button>
          {returnPath && onReturn && (
            <Button type="button" variant="secondary" onClick={onReturn}>
              {copy.returnToPrevious}
            </Button>
          )}
        </div>
      </form>
    </section>
  );
}
