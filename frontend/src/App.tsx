/// <reference types="vite/client" />
import { ShieldCheck } from "lucide-react";
import { lazy, Suspense, useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import {
  LANGUAGE_KEY,
  PATIENT_KEY,
  SESSION_KEY,
  TOKEN_KEY,
  getChatSessionId,
  historyApi,
  type ChatSummary,
  latestAssistantText,
  requestApi,
  type AuthMode,
  type ChatMessage,
  type Patient,
} from "./api";
import { AuthView } from "./components/AuthView";
import { PortalView } from "./components/PortalView";
import { apiError, errorCode, text, type ErrorCode, type Language } from "./i18n";
import { applyRouteSeo } from "./seo/metadata";

function initialResetTokenFromUrl(): string {
  const params = new URLSearchParams(window.location.search);
  const token = params.get("token")?.trim() ?? "";
  if (token) {
    params.delete("token");
    const nextSearch = params.toString();
    const cleanUrl = window.location.pathname + (nextSearch ? "?" + nextSearch : "") + window.location.hash;
    window.history.replaceState({}, "", cleanUrl);
  }
  return token;
}

const ShellGallery = import.meta.env.DEV && import.meta.env.VITE_CAREDESK_SHELL_GALLERY === "1"
  ? lazy(() => import("./ui/fixtures/ShellGallery")) : undefined;
const WorkplaceTeam = import.meta.env.VITE_WORKPLACE_GRANTS_ENABLED === "1"
  ? lazy(() => import("./features/workplace-grants/Team")) : undefined;
const ClinicSetup = import.meta.env.VITE_CLINIC_DIRECTORY_ENABLED === "1"
  ? lazy(() => import("./features/clinics/Setup")) : undefined;
const ProviderDiscovery = import.meta.env.VITE_PROVIDER_DISCOVERY_ENABLED === "1"
  ? lazy(() => import("./features/search/Discovery")) : undefined;
const DoctorInventory = import.meta.env.VITE_DOCTOR_INVENTORY_ENABLED === "1"
  ? lazy(() => import("./features/scheduling/Scheduling")) : undefined;
const BookingAuthority = import.meta.env.VITE_BOOKING_AUTHORITY_ENABLED === "1"
  ? lazy(() => import("./features/booking/Booking")) : undefined;
const PatientPortal = import.meta.env.VITE_PATIENT_PORTAL_ENABLED === "1"
  ? lazy(() => import("./features/patient-portal/PatientPortal")) : undefined;
const PrivacyRights = import.meta.env.VITE_PRIVACY_RIGHTS_ENABLED === "1"
  ? lazy(() => import("./features/privacy/PrivacyRights")) : undefined;
const ClinicShift = import.meta.env.VITE_CLINIC_SHIFT_ENABLED === "1"
  ? lazy(() => import("./features/desk/ClinicShift")) : undefined;
const SandboxFinance = import.meta.env.VITE_SANDBOX_PAYMENTS_ENABLED === "1"
  ? lazy(() => import("./features/finance/Finance")) : undefined;
const Subscriptions = import.meta.env.VITE_SUBSCRIPTIONS_ENABLED === "1"
  ? lazy(() => import("./features/subscriptions/Subscriptions")) : undefined;
const PlatformAdmin = import.meta.env.VITE_PLATFORM_ADMIN_ENABLED === "1"
  ? lazy(() => import("./features/platform-admin/PlatformAdmin")) : undefined;
const Outcomes = import.meta.env.VITE_OUTCOMES_ENABLED === "1"
  ? lazy(() => import("./features/outcomes/Outcomes")) : undefined;
const ApprovedChannel = import.meta.env.VITE_APPROVED_CHANNEL_ENABLED === "1"
  ? lazy(() => import("./features/approved-channel/ApprovedChannel")) : undefined;
const SupportGovernance = import.meta.env.VITE_SUPPORT_GOVERNANCE_ENABLED === "1"
  ? lazy(() => import("./features/support/SupportGovernance")) : undefined;
const SUPPORT_PATHS = [
  "/work/handoffs", "/work/activity", "/work/inbox",
  "/admin", "/admin/support", "/admin/users", "/admin/settings", "/admin/health", "/admin/audit",
];
const GroundedReception = import.meta.env.VITE_AI_RECEPTIONIST_ENABLED === "1"
  ? lazy(() => import("./features/assistant/GroundedReception")) : undefined;
const ASSISTANT_PATHS = ["/me/chat", "/me/chats", "/work/assistant", "/work/knowledge", "/work/assistant/handoffs", "/work/handoffs"];
const QueueUpdates = import.meta.env.VITE_QUEUE_UPDATES_ENABLED === "1"
  ? lazy(() => import("./features/queue/QueueUpdates")) : undefined;
const LocalDiscovery = import.meta.env.VITE_LOCAL_DISCOVERY_ENABLED === "1"
  ? lazy(() => import("./features/local-discovery/LocalDiscovery")) : undefined;
const DelegationAccess = (import.meta.env.VITE_DELEGATED_ACCESS_ENABLED === "1"
  || import.meta.env.VITE_PATIENT_FAVORITES_ENABLED === "1")
  ? lazy(() => import("./features/delegation/Delegation")) : undefined;
const SHIFT_PATHS = ["/work/today", "/work/book", "/work/patients", "/work/queue", "/work/doctor", "/work/payments", "/work/close"];
const CLINIC_PATHS = ["/work/start", "/work/applications", "/work/branches", "/work/offerings", "/work/preview", "/work/profile", "/admin/clinics", "/admin/doctors"];

export default function App() {
  const currentPath = window.location.pathname;
  useEffect(() => {
    applyRouteSeo(currentPath);
  }, [currentPath]);
  if (Outcomes && (["/work/performance", "/work/reviews", "/admin/reviews", "/admin/analytics", "/admin/ai"].includes(currentPath)
    || /^\/visits\/[a-f0-9-]{36}\/review$/i.test(currentPath))) {
    return <Suspense fallback={null}><Outcomes /></Suspense>;
  }
  if (ApprovedChannel && ["/work/integrations", "/admin/channel-approvals"].includes(currentPath)) {
    return <Suspense fallback={null}><ApprovedChannel /></Suspense>;
  }
  if (Subscriptions && currentPath === "/work/subscription") {
    return <Suspense fallback={null}><Subscriptions /></Suspense>;
  }
  if (PlatformAdmin && (currentPath === "/admin" || /^\/admin\/(?:analytics|ai|platform(?:\/[a-z]+)?)$/.test(currentPath)
    || (import.meta.env.VITE_SUBSCRIPTIONS_ENABLED === "1" && currentPath === "/admin/subscriptions"))) {
    return <Suspense fallback={null}><PlatformAdmin /></Suspense>;
  }
  if (LocalDiscovery && currentPath === "/nearby") {
    return <Suspense fallback={null}><LocalDiscovery /></Suspense>;
  }
  if (DelegationAccess && (
    (import.meta.env.VITE_DELEGATED_ACCESS_ENABLED === "1" && currentPath === "/me/family")
    || currentPath === "/me/favorites"
  )) {
    return <Suspense fallback={null}><DelegationAccess /></Suspense>;
  }
  if (QueueUpdates && (["/me/waiting", "/me/notifications", "/work/queue/updates"].includes(currentPath)
    || /^\/visits\/[A-Za-z0-9_-]+\/queue$/.test(currentPath))) {
    return <Suspense fallback={null}><QueueUpdates /></Suspense>;
  }
  if (SandboxFinance && (
    ["/me/payments", "/work/settlements", "/admin/payments"].includes(currentPath) ||
    /^\/(?:visits\/[a-f0-9-]{36}\/pay|payments\/sandbox\/[a-f0-9-]{36})$/i.test(currentPath)
  )) {
    return <Suspense fallback={null}><SandboxFinance /></Suspense>;
  }
  if (SupportGovernance && SUPPORT_PATHS.includes(window.location.pathname)) {
    return <Suspense fallback={null}><SupportGovernance /></Suspense>;
  }
  if (GroundedReception && ASSISTANT_PATHS.includes(window.location.pathname)) {
    return <Suspense fallback={null}><GroundedReception /></Suspense>;
  }
  if (PrivacyRights && ["/me/privacy", "/admin/privacy"].includes(window.location.pathname)) {
    return <Suspense fallback={null}><PrivacyRights /></Suspense>;
  }
  if (ClinicShift && (SHIFT_PATHS.includes(window.location.pathname)
    || /^\/work\/(?:visits|receipts)\/[^/]+$/.test(window.location.pathname))) {
    return <Suspense fallback={null}><ClinicShift /></Suspense>;
  }
  if (PatientPortal && (["/me", "/me/visits", "/me/profile", "/me/help", "/me/sign-in", "/book/review"].includes(window.location.pathname)
    || /^\/book\/[^/]+$/.test(window.location.pathname)
    || /^\/visits\/[^/]+(?:\/(?:receipt|move|cancel))?$/.test(window.location.pathname))) {
    return <Suspense fallback={null}><PatientPortal /></Suspense>;
  }
  if (BookingAuthority && (window.location.pathname === "/book/review"
    || /^\/visits\/[^/]+(?:\/(?:receipt|move|cancel))?$/.test(window.location.pathname))) {
    return <Suspense fallback={null}><BookingAuthority /></Suspense>;
  }
  if (DoctorInventory && (["/work/calendar", "/work/hours", "/work/closures"].includes(window.location.pathname)
    || /^\/book\/[^/]+$/.test(window.location.pathname))) {
    return <Suspense fallback={null}><DoctorInventory /></Suspense>;
  }
  if (ClinicSetup && CLINIC_PATHS.includes(window.location.pathname)) {
    return <Suspense fallback={null}><ClinicSetup /></Suspense>;
  }
  if (WorkplaceTeam && ["/work/select", "/work/team"].includes(window.location.pathname)) {
    return <Suspense fallback={null}><WorkplaceTeam /></Suspense>;
  }
  if (ShellGallery && window.location.pathname === "/") {
    return <Suspense fallback={null}><ShellGallery /></Suspense>;
  }
  const path = window.location.pathname;
  const guestHome = path === "/" && !new URLSearchParams(window.location.search).has("token") &&
    !sessionStorage.getItem(TOKEN_KEY);
  if (ProviderDiscovery && (guestHome || ["/search", "/specialties", "/clinics", "/compare"].includes(path) ||
    /^\/(?:doctors|clinics)\/[^/]+$/.test(path))) {
    return <Suspense fallback={null}><ProviderDiscovery /></Suspense>;
  }
  return <LegacyApp />;
}

function LegacyApp() {
  const [initialResetToken] = useState(initialResetTokenFromUrl);
  const [language, setLanguage] = useState<Language>(() => localStorage.getItem(LANGUAGE_KEY) === "ar" ? "ar" : "en");
  const [mode, setMode] = useState<AuthMode>(() => initialResetToken ? "reset-confirm" : "login");
  const [token, setToken] = useState(() => sessionStorage.getItem(TOKEN_KEY) ?? "");
  const [patient, setPatient] = useState<Patient | null>(null);
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [resetToken, setResetToken] = useState(initialResetToken);
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [accountBusy, setAccountBusy] = useState(false);
  const [error, setError] = useState<ErrorCode | "">("");
  const [showPatientId, setShowPatientId] = useState(false);
  const [notice, setNotice] = useState("");
  const [portalNotice, setPortalNotice] = useState("");
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [sessions, setSessions] = useState<ChatSummary[]>([]);
  const [activeId, setActiveId] = useState("");
  const [historyBusy, setHistoryBusy] = useState(false);
  const [historyFailed, setHistoryFailed] = useState(false);
  const historyRequest = useRef<AbortController | null>(null);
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

  useEffect(() => {
    if (!patient || !token) return;
    void updateHistory("restore");
    return () => historyRequest.current?.abort();
  }, [patient, token]);

  function stopChatRequest() {
    chatRequest.current?.abort();
    chatRequest.current = null;
    setSending(false);
  }

  function changeConversation(id: string, rows: ChatMessage[]) {
    stopChatRequest();
    if (id) sessionStorage.setItem(SESSION_KEY, id);
    else sessionStorage.removeItem(SESSION_KEY);
    setActiveId(id);
    setMessages(rows);
    setDraft("");
  }

  async function updateHistory(action: "restore" | "list" | "read" | "delete", id = "") {
    if (action === "read") stopChatRequest();
    historyRequest.current?.abort();
    const controller = new AbortController();
    historyRequest.current = controller;
    const api = historyApi(token, controller.signal);
    setHistoryBusy(true);
    setHistoryFailed(false);
    try {
      if (action === "delete") {
        await api.remove(id);
        if (controller.signal.aborted) return;
        setSessions(current => current.filter(chat => chat.session_id !== id));
        if (activeId === id) changeConversation("", []);
        return;
      }
      if (action === "restore" || action === "list") {
        const { sessions } = await api.list();
        if (controller.signal.aborted) return;
        setSessions(sessions);
        if (action === "list") return;
        id = sessionStorage.getItem(SESSION_KEY) ?? "";
        if (!id || !sessions.some(chat => chat.session_id === id)) {
          sessionStorage.removeItem(SESSION_KEY);
          return;
        }
      }
      const { messages } = await api.read(id);
      if (!controller.signal.aborted) {
        changeConversation(id, messages.map(row => ({ ...row, id: "saved-" + row.id })));
      }
    } catch (error) {
      if (controller.signal.aborted) return;
      if (error instanceof Error && ["401", "403"].includes(error.message)) {
        await handleLogout("unauthorized_patient");
      } else {
        if (action === "restore") sessionStorage.removeItem(SESSION_KEY);
        setHistoryFailed(true);
      }
    } finally {
      if (historyRequest.current === controller) {
        historyRequest.current = null;
        setHistoryBusy(false);
      }
    }
  }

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

    if (mode === "reset-request") {
      setBusy(true);
      try {
        const response = await requestApi("/api/patients/password-reset/request", {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({ email }),
        });
        const payload = await response.json();
        if (!response.ok) throw new Error(apiError(payload, response.status));
        setNotice(t.resetRequestedNotice);
      } catch (caught) {
        setError(errorCode(caught, "network_error"));
      } finally {
        setBusy(false);
      }
      return;
    }

    if (mode === "reset-confirm") {
      if (password.length < 12) {
        setError("passwordShort");
        return;
      }
      if (password !== confirmPassword) {
        setError("passwordMismatch");
        return;
      }
      setBusy(true);
      try {
        const response = await requestApi("/api/patients/password-reset/confirm", {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "application/json" },
          body: JSON.stringify({ token: resetToken.trim(), new_password: password }),
        });
        const payload = await response.json();
        if (!response.ok) throw new Error(apiError(payload, response.status));
        setResetToken("");
        setPassword("");
        setConfirmPassword("");
        setShowPassword(false);
        setMode("login");
        setNotice(t.resetCompletedNotice);
      } catch (caught) {
        setError(errorCode(caught, "network_error"));
      } finally {
        setBusy(false);
      }
      return;
    }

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
      setPortalNotice("");
      setConfirmingDelete(false);
      setNotice(mode === "register" ? t.accountReady : "");
    } catch (caught) {
      setError(errorCode(caught, "network_error"));
    } finally {
      setBusy(false);
    }
  }

  async function handleLogout(reason: ErrorCode | "" = "", postNotice = "", skipServerRevoke = false) {
    const currentToken = token;
    historyRequest.current?.abort();
    historyRequest.current = null;
    setHistoryBusy(false);
    setHistoryFailed(false);
    setActiveId("");
    setSessions([]);
    stopChatRequest();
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
    setPortalNotice("");
    setConfirmingDelete(false);
    setNotice(postNotice);
    if (currentToken && !skipServerRevoke) {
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

  async function handleExportData() {
    if (!token || accountBusy) return;
    setAccountBusy(true);
    setPortalNotice("");
    try {
      const response = await requestApi("/api/patients/me/export", {
        headers: { Authorization: "Bearer " + token, Accept: "application/json" },
      });
      if (response.status === 401 || response.status === 403) {
        await handleLogout("unauthorized_patient");
        return;
      }
      if (!response.ok) return;
      const payload = await response.json();
      const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
      const objectUrl = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = objectUrl;
      anchor.download = "caredesk-account-export.json";
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(objectUrl);
      setPortalNotice(t.exportReady);
    } catch {
      // Keep session intact if export download fails.
    } finally {
      setAccountBusy(false);
    }
  }

  async function handleDeleteAccount() {
    if (!token || accountBusy) return;
    setAccountBusy(true);
    try {
      const response = await requestApi("/api/patients/me", {
        method: "DELETE",
        headers: { Authorization: "Bearer " + token, Accept: "application/json" },
      });
      if (response.ok) {
        await handleLogout("", t.accountDeletedNotice, true);
      } else if (response.status === 401 || response.status === 403) {
        await handleLogout("unauthorized_patient");
      }
    } finally {
      setAccountBusy(false);
    }
  }

  async function sendMessage(message = draft) {
    const clean = message.trim();
    if (!clean || !patient || !token || historyRequest.current || chatRequest.current || clean.length > 10000) return;
    const controller = new AbortController();
    chatRequest.current = controller;
    const sessionId = getChatSessionId();
    setActiveId(sessionId);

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
          session_id: sessionId,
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

      void updateHistory("list");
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
        history={{
          sessions, activeId, busy: historyBusy, failed: historyFailed,
          onNew: () => changeConversation("", []),
          onRead: id => void updateHistory("read", id),
          onDelete: id => void updateHistory("delete", id),
          onRetry: () => void updateHistory("list"),
        }}
        messages={messages}
        draft={draft}
        sending={sending}
        accountBusy={accountBusy}
        portalNotice={portalNotice}
        confirmingDelete={confirmingDelete}
        chatEnd={chatEnd}
        onToggleLanguage={toggleLanguage}
        onLogout={() => void handleLogout()}
        onTogglePatientId={() => setShowPatientId((v) => !v)}
        onExportData={() => void handleExportData()}
        onToggleConfirmDelete={setConfirmingDelete}
        onDeleteAccount={() => void handleDeleteAccount()}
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
      resetToken={resetToken}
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
      onResetTokenChange={setResetToken}
      onToggleShowPassword={() => setShowPassword((current) => !current)}
      onSubmit={handleAuth}
    />
  );
}
