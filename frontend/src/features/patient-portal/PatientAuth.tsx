import { useId, useRef, useState, type FormEvent } from "react";
import { Button, Field, Password, Phone } from "../../ui/controls/Inputs";
import { Feedback } from "../../ui/feedback/States";
import { useLocale } from "../../ui/locale/LocaleProvider";
import { portalApi, PortalApiError, type AuthResult } from "./api";
import { portalCopy } from "./messages";

export interface PatientAuthProps {
  hasPendingSelection: boolean;
  onAuthenticated: (result: AuthResult) => void;
}

export function PatientAuth({ hasPendingSelection, onAuthenticated }: PatientAuthProps) {
  const { locale } = useLocale();
  const copy = portalCopy(locale);
  const [mode, setMode] = useState<"login" | "register">("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [agreed, setAgreed] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const emailRef = useRef<HTMLInputElement>(null);
  const nameRef = useRef<HTMLInputElement>(null);
  const agreeId = useId();

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setError("");

    if (mode === "register" && !name.trim()) {
      setError(copy.authRequiredError);
      nameRef.current?.focus();
      return;
    }
    if (!email.trim() || !password) {
      setError(copy.authRequiredError);
      emailRef.current?.focus();
      return;
    }
    if (mode === "register" && (!agreed || password.length < 12)) {
      setError(copy.authRequiredError);
      return;
    }

    setBusy(true);
    try {
      const result =
        mode === "login"
          ? await portalApi.login(email.trim(), password, locale)
          : await portalApi.register(
              {
                display_name: name.trim(),
                email: email.trim(),
                password,
                phone: phone.trim() || null,
                locale,
                accept_terms: true,
                policy_version: "v1",
              },
              locale,
            );
      onAuthenticated(result);
    } catch (caught) {
      setError(caught instanceof PortalApiError ? caught.message : copy.unavailable);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="pp-card" aria-labelledby="pp-auth-h1">
      <div className="pp-header">
        <h1 id="pp-auth-h1">{mode === "login" ? copy.authTitle : copy.authRegisterTitle}</h1>
      </div>

      {hasPendingSelection && <Feedback phase="notice" title={copy.authResumeBanner} announce={false} />}
      {error && <Feedback phase="error" title={error} />}

      <div className="pp-tablist" role="tablist" aria-label={copy.signIn}>
        <button
          type="button"
          role="tab"
          className="pp-tab"
          aria-selected={mode === "login"}
          onClick={() => {
            setMode("login");
            setError("");
          }}
        >
          {copy.authTabSignIn}
        </button>
        <button
          type="button"
          role="tab"
          className="pp-tab"
          aria-selected={mode === "register"}
          onClick={() => {
            setMode("register");
            setError("");
          }}
        >
          {copy.authTabRegister}
        </button>
      </div>

      <form className="bk-form cd-form" onSubmit={handleSubmit} noValidate>
        {mode === "register" && (
          <Field label={copy.authName}>
            <input
              ref={nameRef}
              name="display_name"
              type="text"
              autoComplete="name"
              required
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
          </Field>
        )}

        <Field label={copy.authEmail}>
          <input
            ref={emailRef}
            name="email"
            type="email"
            autoComplete="email"
            dir="ltr"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </Field>

        {mode === "register" && (
          <Field label={copy.authPhone}>
            <Phone
              name="phone"
              value={phone}
              onChange={(event) => setPhone(event.target.value)}
            />
          </Field>
        )}

        <Field label={copy.authPassword} hint={mode === "register" ? copy.authPasswordHint : undefined}>
          <Password
            name="password"
            autoComplete={mode === "register" ? "new-password" : "current-password"}
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
          />
        </Field>

        {mode === "register" && (
          <label className="bk-check" htmlFor={agreeId}>
            <input
              id={agreeId}
              type="checkbox"
              checked={agreed}
              onChange={(event) => setAgreed(event.target.checked)}
            />
            <span>{copy.authAgree}</span>
          </label>
        )}

        <div className="pp-actions">
          <Button type="submit" disabled={busy}>
            {mode === "login" ? copy.authSubmitSignIn : copy.authSubmitRegister}
          </Button>
        </div>
      </form>
    </section>
  );
}
