import { ShieldCheck } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import {
  LANGUAGE_KEY,
  PATIENT_KEY,
  SESSION_KEY,
  TOKEN_KEY,
  getChatSessionId,
  latestAssistantText,
  requestApi,
  type AuthMode,
  type ChatMessage,
  type Patient,
} from "./api";
import { AuthView } from "./components/AuthView";
import { PortalView } from "./components/PortalView";
import { apiError, errorCode, text, type ErrorCode, type Language } from "./i18n";

export default function App() {
  const [language, setLanguage] = useState<Language>(() => localStorage.getItem(LANGUAGE_KEY) === "ar" ? "ar" : "en");
  const [mode, setMode] = useState<AuthMode>("login");
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY) ?? "");
  const [patient, setPatient] = useState<Patient | null>(null);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ErrorCode | "">("");
  const [showPatientId, setShowPatientId] = useState(false);
  const [notice, setNotice] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const chatEnd = useRef<HTMLDivElement>(null);
  const chatRequest = useRef<AbortController | null>(null);
  const [checkingSession, setCheckingSession] = useState(() => !!sessionStorage.getItem(TOKEN_KEY));
  const t = text[language];
  const isArabic = language === "ar";

  useEffect(() => {
    localStorage.setItem(LANGUAGE_KEY, language);
    document.documentElement.lang = language;
    document.documentElement.dir = isArabic ? "rtl" : "ltr";
  }, [language, isArabic]);

  useEffect(() => {
    sessionStorage.removeItem(PATIENT_KEY);
    if (!token) {
      setPatient(null);
      setCheckingSession(false);
      return;
    }
    const controller = new AbortController();
    setCheckingSession(true);
    requestApi("/api/patients/me", {
      headers: { Authorization: "Bearer " + token, Accept: "application/json" },
      signal: controller.signal,
    })
      .then(async (response) => {
        const payload = await response.json();
        if (!response.ok || !payload.patient?.patient_id) throw new Error("Session verification failed");
        if (!controller.signal.aborted) setPatient(payload.patient as Patient);
      })
      .catch(() => {
        if (controller.signal.aborted) return;
        sessionStorage.removeItem(TOKEN_KEY);
        sessionStorage.removeItem(SESSION_KEY);
        setToken("");
        setPatient(null);
      })
      .finally(() => {
        if (!controller.signal.aborted) setCheckingSession(false);
      });
    return () => controller.abort();
  }, [token]);

  useEffect(() => {
    chatEnd.current?.scrollIntoView({
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth",
      block: "end",
    });
  }, [messages, sending]);

  function switchMode(next: AuthMode) {
    setMode(next);
    setError("");
    setNotice("");
    setPassword("");
    setConfirmPassword("");
    setShowPassword(false);
  }

  async function handleAuth(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setError("");
    setNotice("");

    if (mode === "register" && password.length < 12) {
      setError("passwordShort");
      return;
    }
    if (mode === "register" && password !== confirmPassword) {
      setError("passwordMismatch");
      return;
    }

    setBusy(true);
    const endpoint = mode === "login" ? "/api/patients/login" : "/api/patients/register";
    const body = mode === "login"
      ? { email, password }
      : { full_name: fullName, email, phone: phone || null, password };

    try {
      const response = await requestApi(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify(body),
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(apiError(payload, response.status));

      const nextToken = String(payload.access_token ?? "");
      const nextPatient = payload.patient as Patient | undefined;
      if (!nextToken || !nextPatient?.patient_id) throw new Error("generic");

      sessionStorage.setItem(TOKEN_KEY, nextToken);
      sessionStorage.removeItem(SESSION_KEY);
      setCheckingSession(true);
      setToken(nextToken);
      setPatient(null); // render the portal only after /patients/me verifies the session
      setMessages([]);
      setDraft("");
      setPassword("");
      setConfirmPassword("");
      setShowPassword(false);
      setNotice(mode === "register" ? t.accountReady : "");
    } catch (caught) {
      setError(errorCode(caught, "network_error"));
    } finally {
      setBusy(false);
    }
  }

  async function handleLogout(reason: ErrorCode | "" = "") {
    const currentToken = token;
    chatRequest.current?.abort();
    chatRequest.current = null;
    setSending(false);
    sessionStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(PATIENT_KEY);
    sessionStorage.removeItem(SESSION_KEY);
    setToken("");
    setPatient(null);
    setMessages([]);
    setDraft("");
    setMode("login");
    setPassword("");
    setConfirmPassword("");
    setShowPassword(false);
    setError(reason);
    setShowPatientId(false);
    setNotice("");
    if (currentToken) {
      try {
        await requestApi("/api/patients/logout", {
          method: "POST",
          headers: { Authorization: "Bearer " + currentToken },
        });
      } catch {
        // The local session is cleared even if server revocation cannot be confirmed.
      }
    }
  }

  async function sendMessage(message = draft) {
    const clean = message.trim();
    if (!clean || !patient || !token || chatRequest.current || clean.length > 10000) return;
    const controller = new AbortController();
    chatRequest.current = controller;

    setDraft("");
    setMessages((current) => [
      ...current,
      { id: "user-" + Date.now(), role: "user", content: clean },
    ]);
    setSending(true);

    try {
      const response = await requestApi("/api/patient/execute", {
        signal: controller.signal,
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: "Bearer " + token,
          Accept: "application/json",
        },
        body: JSON.stringify({
          id_number: Number(patient.patient_id),
          messages: clean,
          session_id: getChatSessionId(),
        }),
      }, 120000);
      const payload = await response.json();
      if (controller.signal.aborted) return;
      if (!response.ok) {
        if (response.status === 401 || response.status === 403) {
          await handleLogout("unauthorized_patient");
          return;
        }
        throw new Error(apiError(payload, response.status));
      }

      const answer = latestAssistantText(payload.messages);
      setMessages((current) => [
        ...current,
        {
          id: "assistant-" + Date.now(),
          role: "assistant",
          content: answer,
          ...(!answer ? { error: "chat_error" as const } : {}),
        },
      ]);
    } catch (caught) {
      if (controller.signal.aborted) return;
      setMessages((current) => [
        ...current,
        {
          id: "error-" + Date.now(),
          role: "assistant",
          content: "",
          error: errorCode(caught, "chat_error"),
        },
      ]);
    } finally {
      if (chatRequest.current === controller) {
        chatRequest.current = null;
        setSending(false);
      }
    }
  }

  function handleComposerKey(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      void sendMessage();
    }
  }

  function toggleLanguage() {
    setLanguage((current) => current === "en" ? "ar" : "en");
  }

  if (checkingSession) {
    return (
      <main className="session-loading" role="status">
        <span className="auth-icon"><ShieldCheck size={24} /></span>
        <p>{t.continue}</p>
      </main>
    );
  }

  if (patient && token) {
    return (
      <PortalView
        language={language}
        t={t}
        patient={patient}
        showPatientId={showPatientId}
        messages={messages}
        draft={draft}
        sending={sending}
        chatEnd={chatEnd}
        onToggleLanguage={toggleLanguage}
        onLogout={() => void handleLogout()}
        onTogglePatientId={() => setShowPatientId((v) => !v)}
        onDraftChange={setDraft}
        onComposerKey={handleComposerKey}
        onSendMessage={(msg) => void sendMessage(msg)}
      />
    );
  }

  return (
    <AuthView
      language={language}
      t={t}
      mode={mode}
      fullName={fullName}
      email={email}
      phone={phone}
      password={password}
      confirmPassword={confirmPassword}
      showPassword={showPassword}
      busy={busy}
      notice={notice}
      error={error}
      onToggleLanguage={toggleLanguage}
      onSwitchMode={switchMode}
      onFullNameChange={setFullName}
      onEmailChange={setEmail}
      onPhoneChange={setPhone}
      onPasswordChange={setPassword}
      onConfirmPasswordChange={setConfirmPassword}
      onToggleShowPassword={() => setShowPassword((current) => !current)}
      onSubmit={handleAuth}
    />
  );
}
