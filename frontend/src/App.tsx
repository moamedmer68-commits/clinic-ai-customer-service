import {
  ArrowLeft,
  ArrowRight,
  CalendarDays,
  CheckCircle2,
  CircleHelp,
  Eye,
  EyeOff,
  HeartPulse,
  Languages,
  LockKeyhole,
  LogOut,
  Mail,
  MessageCircle,
  Phone,
  Send,
  ShieldCheck,
  Sparkles,
  Stethoscope,
  UserRound,
  X,
} from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";

type Language = "en" | "ar";
type AuthMode = "login" | "register";
type Patient = { status: string; patient_id: string; full_name: string };
type ChatMessage = { id: string; role: "user" | "assistant"; content: string; error?: ErrorCode };

const TOKEN_KEY = "caredesk.patient.token";
const PATIENT_KEY = "caredesk.patient.profile"; // legacy cache; remove on startup
const SESSION_KEY = "caredesk.patient.chat-session";
const LANGUAGE_KEY = "caredesk.language";

const text = {
  en: {
    brandSub: "PATIENT CARE PORTAL",
    eyebrow: "CARE THAT FEELS CLOSER",
    headlineA: "Your care,",
    headlineB: "connected.",
    intro: "A simpler way to reach your clinic, get help with appointments, and find the right next step.",
    feature1: "Appointment support",
    feature1Sub: "Get help with booking and changing a visit.",
    feature2: "Clinic information",
    feature2Sub: "Ask questions and get clear, helpful answers.",
    feature3: "Private patient access",
    feature3Sub: "Your account is protected by a personal sign-in.",
    note: "A little more clarity, whenever you need it.",
    signIn: "Sign in",
    create: "Create account",
    welcome: "Welcome back",
    welcomeSub: "Sign in to continue to your patient account.",
    createTitle: "Create your account",
    createSub: "A few details to get your patient account ready.",
    name: "Full name",
    email: "Email address",
    phone: "Phone number (optional)",
    password: "Password",
    confirm: "Confirm password",
    passwordHint: "Use at least 12 characters.",
    signInAction: "Sign in to CareDesk",
    createAction: "Create my account",
    hasAccount: "Already have an account?",
    noAccount: "New to CareDesk?",
    switchToSignIn: "Sign in",
    switchToCreate: "Create account",
    privacy: "Your information is handled securely.",
    security: "Secure patient access",
    passwordMismatch: "Passwords do not match.",
    passwordShort: "Password must be at least 12 characters.",
    genericError: "Something went wrong. Please try again.",
    continue: "Please wait...",
    showPassword: "Show password",
    hidePassword: "Hide password",
    language: "Switch language",
    signedIn: "SIGNED IN SECURELY",
    patientId: "Patient ID",
    signOut: "Sign out",
    assistant: "CareDesk assistant",
    assistantTitle: "How can we help today?",
    assistantSub: "Ask about clinic information or get help with an appointment.",
    online: "Here to help",
    secureSession: "Secure session",
    placeholder: "Type your message...",
    send: "Send message",
    sending: "Sending...",
    suggestionAppointment: "I need help with an appointment.",
    suggestionClinic: "I have a question for the clinic.",
    welcomeMessage: "Hello! I'm your CareDesk assistant. How can I help you today?",
    serviceError: "The assistant is temporarily unavailable. Please try again shortly.",
    chatHint: "Press Enter to send, or Shift + Enter for a new line.",
    sessionNote: "For your privacy, sign out when using a shared device.",
    accountReady: "Your account is ready. You are now signed in.",
    backToSignIn: "Back to sign in",
  },
  ar: {
    brandSub: "بوابة رعاية المرضى",
    eyebrow: "رعايتك أقرب وأسهل",
    headlineA: "رعايتك،",
    headlineB: "في مكان واحد.",
    intro: "طريقة أبسط للتواصل مع العيادة، والاستفسار عن المواعيد، ومعرفة الخطوة المناسبة.",
    feature1: "مساعدة في المواعيد",
    feature1Sub: "مساعدة في حجز الزيارة أو تعديلها.",
    feature2: "معلومات العيادة",
    feature2Sub: "اسأل عن اللي تحتاجه واحصل على إجابة واضحة.",
    feature3: "حساب خاص وآمن",
    feature3Sub: "الوصول إلى حسابك من خلال تسجيل دخول شخصي.",
    note: "معلومات أوضح ومساعدة وقت ما تحتاج.",
    signIn: "تسجيل الدخول",
    create: "إنشاء حساب",
    welcome: "أهلًا بعودتك",
    welcomeSub: "سجّل الدخول للمتابعة إلى حساب المريض.",
    createTitle: "أنشئ حسابك",
    createSub: "أدخل بعض البيانات لإعداد حساب المريض.",
    name: "الاسم بالكامل",
    email: "البريد الإلكتروني",
    phone: "رقم الهاتف (اختياري)",
    password: "كلمة المرور",
    confirm: "تأكيد كلمة المرور",
    passwordHint: "استخدم 12 حرفًا على الأقل.",
    signInAction: "تسجيل الدخول إلى CareDesk",
    createAction: "إنشاء حسابي",
    hasAccount: "لديك حساب بالفعل؟",
    noAccount: "جديد في CareDesk؟",
    switchToSignIn: "تسجيل الدخول",
    switchToCreate: "إنشاء حساب",
    privacy: "نتعامل مع بياناتك بعناية وأمان.",
    security: "دخول آمن للمرضى",
    passwordMismatch: "كلمتا المرور غير متطابقتين.",
    passwordShort: "يجب أن تتكون كلمة المرور من 12 حرفًا على الأقل.",
    genericError: "حدث خطأ. حاول مرة أخرى.",
    continue: "جارٍ المتابعة...",
    showPassword: "إظهار كلمة المرور",
    hidePassword: "إخفاء كلمة المرور",
    language: "تغيير اللغة",
    signedIn: "تم تسجيل الدخول بأمان",
    patientId: "رقم المريض",
    signOut: "تسجيل الخروج",
    assistant: "مساعد CareDesk",
    assistantTitle: "كيف نقدر نساعدك النهارده؟",
    assistantSub: "اسأل عن معلومات العيادة أو اطلب المساعدة بخصوص موعد.",
    online: "متاح للمساعدة",
    secureSession: "جلسة آمنة",
    placeholder: "اكتب رسالتك هنا...",
    send: "إرسال الرسالة",
    sending: "جاري الإرسال...",
    suggestionAppointment: "محتاج مساعدة بخصوص موعد.",
    suggestionClinic: "عندي استفسار للعيادة.",
    welcomeMessage: "أهلًا بيك! أنا مساعد CareDesk. أقدر أساعدك في إيه؟",
    serviceError: "المساعد غير متاح مؤقتًا. حاول مرة أخرى بعد قليل.",
    chatHint: "اضغط Enter للإرسال أو Shift + Enter لسطر جديد.",
    sessionNote: "لحماية خصوصيتك، سجّل الخروج عند استخدام جهاز مشترك.",
    accountReady: "حسابك جاهز. تم تسجيل دخولك.",
    backToSignIn: "العودة لتسجيل الدخول",
  },
} as const;

async function requestApi(path: string, init: RequestInit = {}, timeout = 15000): Promise<Response> {
  return fetch(path, { ...init, signal: init.signal
    ? AbortSignal.any([init.signal, AbortSignal.timeout(timeout)])
    : AbortSignal.timeout(timeout) });
}

function getChatSessionId(): string {
  let id = sessionStorage.getItem(SESSION_KEY);
  if (!id) {
    id = typeof crypto !== "undefined" && "randomUUID" in crypto
      ? crypto.randomUUID()
      : "session-" + Date.now() + "-" + Math.random().toString(36).slice(2);
    sessionStorage.setItem(SESSION_KEY, id);
  }
  return id;
}

const errors = {
  en: {
    invalid_credentials: "Email or password is incorrect.",
    registration_conflict: "An account with this email already exists.",
    login_temporarily_locked: "Too many attempts. Try again in 15 minutes.",
    account_not_approved: "This account is unavailable. Contact clinic support.",
    unauthorized_patient: "Your session has ended. Please sign in again.",
    patient_identity_mismatch: "Your session has ended. Please sign in again.",
    invalid_request: "Please check the information you entered.",
    service_unavailable: "The service is temporarily unavailable. Please try again later.",
    network_error: "Connection failed. Check your connection and try again.",
    chat_error: "The reply could not be confirmed. Check your booking before sending another request.",
    passwordMismatch: "Passwords do not match.",
    passwordShort: "Password must be at least 12 characters.",
    generic: "Something went wrong. Please try again.",
  },
  ar: {
    invalid_credentials: "البريد الإلكتروني أو كلمة المرور غير صحيحة.",
    registration_conflict: "يوجد حساب بالفعل بهذا البريد الإلكتروني.",
    login_temporarily_locked: "محاولات كثيرة. حاول مرة أخرى بعد 15 دقيقة.",
    account_not_approved: "الحساب غير متاح. تواصل مع دعم العيادة.",
    unauthorized_patient: "انتهت جلستك. سجّل الدخول مرة أخرى.",
    patient_identity_mismatch: "انتهت جلستك. سجّل الدخول مرة أخرى.",
    invalid_request: "راجع البيانات التي أدخلتها.",
    service_unavailable: "الخدمة غير متاحة مؤقتًا. حاول لاحقًا.",
    network_error: "تعذر الاتصال. تحقق من الإنترنت وحاول مرة أخرى.",
    chat_error: "تعذر تأكيد الرد. تحقق من حجزك قبل إرسال طلب آخر.",
    passwordMismatch: "كلمتا المرور غير متطابقتين.",
    passwordShort: "يجب أن تتكون كلمة المرور من 12 حرفًا على الأقل.",
    generic: "حدث خطأ. حاول مرة أخرى.",
  },
} as const;

type ErrorCode = keyof typeof errors.en;

function apiError(payload: unknown, status: number): ErrorCode {
  const code = (payload as { error?: { code?: unknown } } | null)?.error?.code;
  if (typeof code === "string" && Object.prototype.hasOwnProperty.call(errors.en, code)) return code as ErrorCode;
  if (status === 422) return "invalid_request";
  return status >= 500 ? "service_unavailable" : "generic";
}

function errorCode(caught: unknown, fallback: ErrorCode): ErrorCode {
  if (caught instanceof Error && Object.prototype.hasOwnProperty.call(errors.en, caught.message)) return caught.message as ErrorCode;
  return fallback;
}

function latestAssistantText(messages: unknown): string {
  if (!Array.isArray(messages)) return "";
  const latest = [...messages].reverse().find((item) => item && item.type === "ai");
  if (!latest) return "";
  if (typeof latest.content === "string") return latest.content;
  if (Array.isArray(latest.content)) {
    return (latest.content as Array<{ type?: string; text?: unknown } | null>)
      .flatMap((block) => block?.type === "text" && typeof block.text === "string" ? [block.text] : [])
      .join("\n");
  }
  return "";
}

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
    chatEnd.current?.scrollIntoView({ behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "instant" : "smooth", block: "end" });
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
    return <main className="session-loading" role="status">
      <span className="auth-icon"><ShieldCheck size={24} /></span>
      <p>{t.continue}</p>
    </main>;
  }

  if (patient && token) {
    return (
      <div className="portal-page">
        <header className="portal-header">
          <a className="brand" href="/" aria-label="CareDesk">
            <span className="brand-mark"><HeartPulse size={22} /></span>
            <span className="brand-copy"><strong>CareDesk</strong><small>{t.brandSub}</small></span>
          </a>
          <div className="portal-actions">
            <button className="language-button" onClick={toggleLanguage} aria-label={t.language}>
              <Languages size={16} /> {isArabic ? "English" : "العربية"}
            </button>
            <div className="patient-chip">
              <span className="avatar"><UserRound size={17} /></span>
              <span><strong>{patient.full_name}</strong><small>{t.patientId}: <bdi>{"••••" + patient.patient_id.slice(-4)}</bdi></small></span>
            </div>
            <button className="icon-button" onClick={() => void handleLogout()} aria-label={t.signOut} title={t.signOut}>
              <LogOut size={18} />
            </button>
          </div>
        </header>

        <main className="portal-layout" dir={isArabic ? "rtl" : "ltr"}>
          <aside className="portal-sidebar">
            <div className="sidebar-caption">{isArabic ? "مساحتك الصحية" : "YOUR SPACE"}</div>
            <div className="sidebar-link active"><MessageCircle size={18} /> {t.assistant}</div>
            <div className="sidebar-security"><ShieldCheck size={17} /><span>{t.sessionNote}</span></div>
          </aside>

          <section className="assistant-section">
            <div className="page-heading">
              <div>
                <span className="eyebrow"><Sparkles size={15} /> {t.signedIn}</span>
                <h1>{isArabic ? "أهلًا " + patient.full_name.split(" ")[0] : "Welcome, " + patient.full_name.split(" ")[0]}</h1>
                <p>{t.assistantSub}</p>
              </div>
              <button type="button" className="patient-id-badge" aria-pressed={showPatientId}
                aria-label={showPatientId ? (isArabic ? "إخفاء رقم المريض" : "Hide patient ID") : (isArabic ? "إظهار رقم المريض" : "Show patient ID")}
                onClick={() => setShowPatientId(v => !v)}>
                {showPatientId ? <EyeOff size={15} /> : <Eye size={15} />} {t.patientId}: <bdi>{showPatientId ? patient.patient_id : "••••" + patient.patient_id.slice(-4)}</bdi>
              </button>
            </div>

            <section className="assistant-card">
              <div className="assistant-card-header">
                <div className="assistant-avatar"><HeartPulse size={23} /></div>
                <div className="assistant-heading-copy">
                  <h2>{t.assistant}</h2>
                  <p><span className="online-dot" /> {t.online}</p>
                </div>
                <span className="secure-pill"><ShieldCheck size={14} /> {t.secureSession}</span>
              </div>

              <div className="chat-stream" aria-live="polite">
                {messages.length === 0 ? (
                  <div className="chat-empty">
                    <div className="chat-empty-icon"><MessageCircle size={28} /></div>
                    <h3>{t.assistantTitle}</h3>
                    <p>{t.assistantSub}</p>
                    <div className="suggestion-row">
                      <button onClick={() => void sendMessage(t.suggestionAppointment)}>
                        <CalendarDays size={16} /> {t.suggestionAppointment}
                      </button>
                      <button onClick={() => void sendMessage(t.suggestionClinic)}>
                        <CircleHelp size={16} /> {t.suggestionClinic}
                      </button>
                    </div>
                  </div>
                ) : messages.map((message) => (
                  <div key={message.id} className={"message-row " + message.role}>
                    {message.role === "assistant" && <span className="message-avatar"><HeartPulse size={15} /></span>}
                    <div className="message-bubble" dir="auto">{message.error ? errors[language][message.error] : message.content}</div>
                  </div>
                ))}
                {sending && <div className="typing-indicator"><span /><span /><span /> {t.sending}</div>}
                <div ref={chatEnd} />
              </div>

              <form className="composer" onSubmit={(event) => { event.preventDefault(); void sendMessage(); }}>
                <textarea
                  dir="auto"
                  value={draft}
                  onChange={(event) => setDraft(event.target.value)}
                  onKeyDown={handleComposerKey}
                  placeholder={t.placeholder}
                  aria-label={t.placeholder}
                  rows={2}
                  maxLength={10000}
                  disabled={sending}
                />
                <button className="send-button" type="submit" disabled={!draft.trim() || sending} aria-label={t.send}>
                  <Send size={18} />
                </button>
              </form>
              <p className="composer-hint">{t.chatHint}</p>
            </section>
          </section>
        </main>
      </div>
    );
  }

  return (
    <main className="auth-page" dir={isArabic ? "rtl" : "ltr"}>
      <div className="auth-shell">
        <section className="brand-panel">
          <div className="brand-panel-top">
            <a className="brand" href="/" aria-label="CareDesk">
              <span className="brand-mark"><HeartPulse size={23} /></span>
              <span className="brand-copy"><strong>CareDesk</strong><small>{t.brandSub}</small></span>
            </a>
            <button className="language-button" onClick={toggleLanguage} aria-label={t.language}>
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
            <button className="language-button" onClick={toggleLanguage} aria-label={t.language}>
              <Languages size={16} /> {isArabic ? "English" : "العربية"}
            </button>
          </div>

          <div className="auth-card">
            <div className="auth-heading">
              <span className="auth-icon"><Stethoscope size={22} /></span>
              <span className="auth-kicker">{isArabic ? "حساب المريض" : "PATIENT ACCOUNT"}</span>
              <h2>{mode === "login" ? t.welcome : t.createTitle}</h2>
              <p>{mode === "login" ? t.welcomeSub : t.createSub}</p>
            </div>

            <div className="auth-tabs" role="group" aria-label={isArabic ? "\u0627\u0644\u062d\u0633\u0627\u0628" : "Authentication"}>
              <button type="button" aria-pressed={mode === "login"} className={mode === "login" ? "selected" : ""} disabled={busy} onClick={() => switchMode("login")}>
                {t.signIn}
              </button>
              <button type="button" aria-pressed={mode === "register"} className={mode === "register" ? "selected" : ""} disabled={busy} onClick={() => switchMode("register")}>
                {t.create}
              </button>
            </div>

            {notice && <div className="notice"><CheckCircle2 size={17} /> {notice}</div>}
            {error && <div className="form-error" role="alert"><X size={16} /> {errors[language][error]}</div>}

            <form className="auth-form" onSubmit={handleAuth}>
              {mode === "register" && (
                <label className="field">
                  <span>{t.name}</span>
                  <div className="input-wrap">
                    <UserRound size={17} />
                    <input
                      value={fullName}
                      onChange={(event) => setFullName(event.target.value)}
                      autoComplete="name"
                      minLength={2}
                      maxLength={160}
                      required
                      placeholder={isArabic ? "اكتب اسمك بالكامل" : "Enter your full name"}
                    />
                  </div>
                </label>
              )}

              <label className="field">
                <span>{t.email}</span>
                <div className="input-wrap">
                  <Mail size={17} />
                  <input
                    type="email"
                    dir="ltr"
                    value={email}
                    onChange={(event) => setEmail(event.target.value)}
                    autoComplete="email"
                    maxLength={254}
                    required
                    placeholder="name@example.com"
                  />
                </div>
              </label>

              {mode === "register" && (
                <label className="field">
                  <span>{t.phone}</span>
                  <div className="input-wrap">
                    <Phone size={17} />
                    <input
                      type="tel"
                      dir="ltr"
                      value={phone}
                      onChange={(event) => setPhone(event.target.value)}
                      autoComplete="tel"
                      maxLength={32}
                      placeholder="+20"
                    />
                  </div>
                </label>
              )}

              <label className="field">
                <span>{t.password}</span>
                <div className="input-wrap">
                  <LockKeyhole size={17} />
                  <input
                    type={showPassword ? "text" : "password"}
                    aria-label={t.password}
                    aria-describedby={mode === "register" ? "password-hint" : undefined}
                    value={password}
                    onChange={(event) => setPassword(event.target.value)}
                    autoComplete={mode === "login" ? "current-password" : "new-password"}
                    minLength={mode === "register" ? 12 : 1}
                    maxLength={128}
                    required
                    placeholder={mode === "register" ? t.passwordHint : "••••••••••••"}
                  />
                  <button
                    className="password-toggle"
                    type="button"
                    onClick={() => setShowPassword((current) => !current)}
                    aria-label={showPassword ? t.hidePassword : t.showPassword}
                  >
                    {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
                  </button>
                </div>
                {mode === "register" && <small id="password-hint" className="field-hint">{t.passwordHint}</small>}
              </label>

              {mode === "register" && (
                <label className="field">
                  <span>{t.confirm}</span>
                  <div className="input-wrap">
                    <LockKeyhole size={17} />
                    <input
                      type={showPassword ? "text" : "password"}
                      value={confirmPassword}
                      onChange={(event) => setConfirmPassword(event.target.value)}
                      autoComplete="new-password"
                      minLength={12}
                      maxLength={128}
                      required
                      placeholder={t.confirm}
                    />
                  </div>
                </label>
              )}

              <button className="primary-button" type="submit" disabled={busy}>
                {busy ? <span className="spinner" /> : null}
                {busy ? t.continue : mode === "login" ? t.signInAction : t.createAction}
                {!busy && (isArabic ? <ArrowLeft size={17} /> : <ArrowRight size={17} />)}
              </button>
            </form>

            <div className="auth-switch">
              <span>{mode === "login" ? t.noAccount : t.hasAccount}</span>
              <button type="button" disabled={busy} onClick={() => switchMode(mode === "login" ? "register" : "login")}>
                {mode === "login" ? t.switchToCreate : t.switchToSignIn}
              </button>
            </div>

            <div className="auth-security"><ShieldCheck size={15} /> {t.security}</div>
          </div>

          <p className="form-panel-footer">{t.privacy}</p>
        </section>
      </div>
    </main>
  );
}
