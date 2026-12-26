import {
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  CheckCircle2,
  Eye,
  EyeOff,
  HeartPulse,
  KeyRound,
  Languages,
  LockKeyhole,
  Mail,
  MessageCircle,
  Phone,
  ShieldCheck,
  Sparkles,
  Stethoscope,
  UserRound,
  X,
} from "lucide-react";
import type { FormEvent } from "react";
import type { AuthMode } from "../api";
import { errors, type Copy, type ErrorCode, type Language } from "../i18n";

type AuthViewProps = {
  language: Language;
  t: Copy;
  mode: AuthMode;
  fullName: string;
  email: string;
  phone: string;
  password: string;
  confirmPassword: string;
  resetToken: string;
  showPassword: boolean;
  busy: boolean;
  notice: string;
  error: ErrorCode | "";
  onToggleLanguage: () => void;
  onSwitchMode: (mode: AuthMode) => void;
  onFullNameChange: (value: string) => void;
  onEmailChange: (value: string) => void;
  onPhoneChange: (value: string) => void;
  onPasswordChange: (value: string) => void;
  onConfirmPasswordChange: (value: string) => void;
  onResetTokenChange: (value: string) => void;
  onToggleShowPassword: () => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
};

export function AuthView({
  language,
  t,
  mode,
  fullName,
  email,
  phone,
  password,
  confirmPassword,
  resetToken,
  showPassword,
  busy,
  notice,
  error,
  onToggleLanguage,
  onSwitchMode,
  onFullNameChange,
  onEmailChange,
  onPhoneChange,
  onPasswordChange,
  onConfirmPasswordChange,
  onResetTokenChange,
  onToggleShowPassword,
  onSubmit,
}: AuthViewProps) {
  const isArabic = language === "ar";
  const isReset = mode === "reset-request" || mode === "reset-confirm";

  const headingTitle =
    mode === "login"
      ? t.welcome
      : mode === "register"
        ? t.createTitle
        : mode === "reset-request"
          ? t.resetTitle
          : t.resetConfirmTitle;

  const headingSub =
    mode === "login"
      ? t.welcomeSub
      : mode === "register"
        ? t.createSub
        : mode === "reset-request"
          ? t.resetSub
          : t.resetConfirmSub;

  const actionLabel =
    mode === "login"
      ? t.signInAction
      : mode === "register"
        ? t.createAction
        : mode === "reset-request"
          ? t.requestResetAction
          : t.confirmResetAction;

  return (
    <main className="auth-page" dir={isArabic ? "rtl" : "ltr"}>
      <div className="auth-shell">
        <section className="brand-panel">
          <div className="brand-panel-top">
            <a className="brand" href="/" aria-label="CareDesk">
              <span className="brand-mark"><HeartPulse size={23} /></span>
              <span className="brand-copy"><strong>CareDesk</strong><small>{t.brandSub}</small></span>
            </a>
            <button className="language-button" onClick={onToggleLanguage} aria-label={t.language}>
              <Languages size={16} /> {isArabic ? "English" : "العربية"}
            </button>
          </div>

          <div className="brand-panel-content">
            <span className="eyebrow"><Sparkles size={15} /> {t.eyebrow}</span>
            <h1>{t.headlineA}<br /><em>{t.headlineB}</em></h1>
            <p className="brand-intro">{t.intro}</p>

            <div className="feature-list">
              <div className="feature-item">
                <span className="feature-icon mint"><CalendarDays size={19} /></span>
                <span><strong>{t.feature1}</strong><small>{t.feature1Sub}</small></span>
                <CheckCircle2 className="feature-check" size={17} />
              </div>
              <div className="feature-item">
                <span className="feature-icon blue"><MessageCircle size={19} /></span>
                <span><strong>{t.feature2}</strong><small>{t.feature2Sub}</small></span>
                <CheckCircle2 className="feature-check" size={17} />
              </div>
              <div className="feature-item">
                <span className="feature-icon violet"><ShieldCheck size={19} /></span>
                <span><strong>{t.feature3}</strong><small>{t.feature3Sub}</small></span>
                <CheckCircle2 className="feature-check" size={17} />
              </div>
            </div>

            <div className="brand-note">
              <span className="note-icon"><HeartPulse size={19} /></span>
              <span>{t.note}</span>
            </div>
          </div>

          <div className="brand-panel-footer">
            <span><ShieldCheck size={15} /> {t.privacy}</span>
            <span>© 2026 CareDesk</span>
          </div>
          <div className="decor decor-a" />
          <div className="decor decor-b" />
        </section>

        <section className="form-panel">
          <div className="mobile-brand">
            <a className="brand" href="/" aria-label="CareDesk">
              <span className="brand-mark"><HeartPulse size={21} /></span>
              <span className="brand-copy"><strong>CareDesk</strong><small>{t.brandSub}</small></span>
            </a>
            <button className="language-button" onClick={onToggleLanguage} aria-label={t.language}>
              <Languages size={16} /> {isArabic ? "English" : "العربية"}
            </button>
          </div>

          <div className="auth-card">
            <div className="auth-heading">
              <span className="auth-icon"><Stethoscope size={22} /></span>
              <span className="auth-kicker">{isArabic ? "حساب المريض" : "PATIENT ACCOUNT"}</span>
              <h2>{headingTitle}</h2>
              <p>{headingSub}</p>
            </div>

            {!isReset && (
              <div className="auth-tabs" role="group" aria-label={isArabic ? "\u0627\u0644\u062d\u0633\u0627\u0628" : "Authentication"}>
                <button type="button" aria-pressed={mode === "login"} className={mode === "login" ? "selected" : ""} disabled={busy} onClick={() => onSwitchMode("login")}>
                  {t.signIn}
                </button>
                <button type="button" aria-pressed={mode === "register"} className={mode === "register" ? "selected" : ""} disabled={busy} onClick={() => onSwitchMode("register")}>
                  {t.create}
                </button>
              </div>
            )}

            {notice && <div className="notice" role="status"><CheckCircle2 size={17} /> {notice}</div>}
            {error && <div className="form-error" role="alert"><X size={16} /> {errors[language][error]}</div>}

            <form className="auth-form" onSubmit={onSubmit}>
              {mode === "register" && (
                <label className="field">
                  <span>{t.name}</span>
                  <div className="input-wrap">
                    <UserRound size={17} />
                    <input
                      value={fullName}
                      onChange={(event) => onFullNameChange(event.target.value)}
                      autoComplete="name"
                      minLength={2}
                      maxLength={160}
                      required
                      placeholder={isArabic ? "اكتب اسمك بالكامل" : "Enter your full name"}
                    />
                  </div>
                </label>
              )}

              {mode !== "reset-confirm" && (
                <label className="field">
                  <span>{t.email}</span>
                  <div className="input-wrap">
                    <Mail size={17} />
                    <input
                      type="email"
                      dir="ltr"
                      value={email}
                      onChange={(event) => onEmailChange(event.target.value)}
                      autoComplete="email"
                      maxLength={254}
                      required
                      placeholder="name@example.com"
                    />
                  </div>
                </label>
              )}

              {mode === "register" && (
                <label className="field">
                  <span>{t.phone}</span>
                  <div className="input-wrap">
                    <Phone size={17} />
                    <input
                      type="tel"
                      dir="ltr"
                      value={phone}
                      onChange={(event) => onPhoneChange(event.target.value)}
                      autoComplete="tel"
                      maxLength={32}
                      placeholder="+20"
                    />
                  </div>
                </label>
              )}

              {mode === "reset-confirm" && (
                <label className="field">
                  <span>{t.resetToken}</span>
                  <div className="input-wrap">
                    <KeyRound size={17} />
                    <input
                      dir="ltr"
                      value={resetToken}
                      onChange={(event) => onResetTokenChange(event.target.value)}
                      autoComplete="one-time-code"
                      minLength={16}
                      maxLength={256}
                      required
                      placeholder={t.resetToken}
                    />
                  </div>
                </label>
              )}

              {mode !== "reset-request" && (
                <label className="field">
                  <span>{mode === "reset-confirm" ? t.newPassword : t.password}</span>
                  <div className="input-wrap">
                    <LockKeyhole size={17} />
                    <input
                      type={showPassword ? "text" : "password"}
                      aria-label={mode === "reset-confirm" ? t.newPassword : t.password}
                      aria-describedby={mode === "register" || mode === "reset-confirm" ? "password-hint" : undefined}
                      value={password}
                      onChange={(event) => onPasswordChange(event.target.value)}
                      autoComplete={mode === "login" ? "current-password" : "new-password"}
                      minLength={mode === "login" ? 1 : 12}
                      maxLength={128}
                      required
                      placeholder={mode === "login" ? "••••••••••••" : t.passwordHint}
                    />
                    <button
                      className="password-toggle"
                      type="button"
                      onClick={onToggleShowPassword}
                      aria-label={showPassword ? t.hidePassword : t.showPassword}
                    >
                      {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                    </button>
                  </div>
                  {(mode === "register" || mode === "reset-confirm") && (
                    <small id="password-hint" className="field-hint">{t.passwordHint}</small>
                  )}
                </label>
              )}

              {(mode === "register" || mode === "reset-confirm") && (
                <label className="field">
                  <span>{t.confirm}</span>
                  <div className="input-wrap">
                    <LockKeyhole size={17} />
                    <input
                      type={showPassword ? "text" : "password"}
                      value={confirmPassword}
                      onChange={(event) => onConfirmPasswordChange(event.target.value)}
                      autoComplete="new-password"
                      minLength={12}
                      maxLength={128}
                      required
                      placeholder={t.confirm}
                    />
                  </div>
                </label>
              )}

              {mode === "login" && (
                <div className="auth-inline-link">
                  <button type="button" disabled={busy} onClick={() => onSwitchMode("reset-request")}>
                    {t.forgotPassword}
                  </button>
                </div>
              )}

              <button className="primary-button" type="submit" disabled={busy}>
                {busy ? <span className="spinner" /> : null}
                {busy ? t.continue : actionLabel}
                {!busy && (isArabic ? <ArrowLeft size={17} /> : <ArrowRight size={17} />)}
              </button>
            </form>

            {isReset ? (
              <div className="auth-switch">
                {mode === "reset-request" && (
                  <button type="button" disabled={busy} onClick={() => onSwitchMode("reset-confirm")}>
                    {t.haveResetToken}
                  </button>
                )}
                <button type="button" disabled={busy} onClick={() => onSwitchMode("login")}>
                  {t.backToSignIn}
                </button>
              </div>
            ) : (
              <div className="auth-switch">
                <span>{mode === "login" ? t.noAccount : t.hasAccount}</span>
                <button type="button" disabled={busy} onClick={() => onSwitchMode(mode === "login" ? "register" : "login")}>
                  {mode === "login" ? t.switchToCreate : t.switchToSignIn}
                </button>
              </div>
            )}

            <div className="auth-security"><ShieldCheck size={15} /> {t.security}</div>
          </div>

          <p className="form-panel-footer">{t.privacy}</p>
        </section>
      </div>
    </main>
  );
}
