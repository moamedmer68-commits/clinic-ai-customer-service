export const views = ["overview", "clinics", "doctors", "users", "payments", "catalog", "settings",
  "health", "audit", "privacy", "decisions"] as const;
export type View = typeof views[number];

const en = {
  skip: "Skip to content", navigation: "Platform navigation", support: "Support cases",
  clinic: "Clinic", platform: "Whole platform", publication: "Clinic publication", reason: "Reason",
  revision: "Revision", apply: "Apply", decline: "Decline",
  rollback: "Propose rollback", confirm: "Confirm decision", back: "Go back", saved: "Decision recorded.",
  loading: "Loading records…", unavailable: "This platform view is unavailable.", empty: "No records to show.",
  retry: "Try again", yes: "Yes", no: "No", unknown: "Unavailable",
  views: {
    overview: "Platform overview", clinics: "Clinics", doctors: "Doctor verification", users: "Staff accounts",
    payments: "Payment monitoring", catalog: "Reference directory", settings: "Platform configuration",
    health: "Health and alerts", audit: "Audit history", privacy: "Privacy oversight", decisions: "Decision queue",
  } as Record<View, string>,
  labels: {
    suspend: "Propose suspension", reopen: "Propose reopening", active: "Active", suspended: "Suspended",
    pending: "Pending", applied: "Applied", declined: "Declined", expired: "Expired",
    policy: "Policy", continuity: "Care continuity", verification: "Verification", rollback: "Rollback",
    enable_publication: "Propose publishing", disable_publication: "Propose pausing publication",
    enabled: "Enabled", disabled: "Disabled",
    active_clinics: "Active clinics", pending_decisions: "Pending decisions", pending_verifications: "Pending verifications",
    billing_exceptions: "Billing exceptions", active_holds: "Active legal holds", retention_rules: "Retention rules",
  } as Record<string, string>,
};

const ar: typeof en = {
  skip: "انتقل للمحتوى", navigation: "أقسام إدارة المنصة", support: "حالات الدعم",
  clinic: "العيادة", platform: "المنصة كلها", publication: "نشر العيادات", reason: "السبب",
  revision: "النسخة", apply: "نفّذ", decline: "ارفض",
  rollback: "اقترح التراجع", confirm: "أكّد القرار", back: "ارجع", saved: "اتسجّل القرار.",
  loading: "جارٍ تحميل السجلات…", unavailable: "القسم ده مش متاح.", empty: "مفيش سجلات للعرض.",
  retry: "حاول تاني", yes: "نعم", no: "لا", unknown: "مش متاح",
  views: {
    overview: "نظرة عامة على المنصة", clinics: "العيادات", doctors: "التحقق من الأطباء", users: "حسابات الموظفين",
    payments: "متابعة المدفوعات", catalog: "الدليل المرجعي", settings: "إعدادات المنصة",
    health: "حالة الخدمة والتنبيهات", audit: "سجل التدقيق", privacy: "متابعة الخصوصية", decisions: "قائمة القرارات",
  },
  labels: {
    suspend: "اقترح الإيقاف", reopen: "اقترح إعادة الفتح", active: "نشطة", suspended: "موقوفة",
    pending: "قيد المراجعة", applied: "اتنفّذ", declined: "مرفوض", expired: "انتهت المدة",
    policy: "السياسة", continuity: "استمرارية الرعاية", verification: "التحقق", rollback: "التراجع",
    enable_publication: "اقترح النشر", disable_publication: "اقترح إيقاف النشر", enabled: "مفعّل", disabled: "متوقف",
    active_clinics: "العيادات النشطة", pending_decisions: "قرارات قيد المراجعة", pending_verifications: "طلبات تحقق معلقة",
    billing_exceptions: "استثناءات المدفوعات", active_holds: "حجوزات قانونية نشطة", retention_rules: "قواعد الاحتفاظ بالبيانات",
  },
};

export const copy = { "en-EG": en, "ar-EG": ar };
