import type { Locale } from "../../ui/locale/messages";

export interface PrivacyCopy {
  skipToMain: string;
  switchLangLabel: string;
  navPatient: string;
  navAdmin: string;
  tzCaption: string;
  p12Title: string;
  p12Lead: string;
  a13Title: string;
  a13Lead: string;
  loadingLabel: string;
  retryLabel: string;
  requiredHeading: string;
  requiredNote: string;
  optionalHeading: string;
  optionalNote: string;
  grantedBadge: string;
  withdrawnBadge: string;
  grantAction: string;
  withdrawAction: string;
  correctionHeading: string;
  correctionNote: string;
  phoneLabel: string;
  displayNameLabel: string;
  reasonLabel: string;
  reasonHint: string;
  submitCorrection: string;
  correctionSuccess: string;
  requestsHeading: string;
  requestsNote: string;
  requestExport: string;
  requestErasure: string;
  requestNoteLabel: string;
  emptyRequests: string;
  stepUpTitle: string;
  stepUpDesc: string;
  stepUpCodeLabel: string;
  stepUpSubmit: string;
  stepUpCancel: string;
  stepUpVerified: string;
  downloadOnce: string;
  downloadHint: string;
  downloadConsumed: string;
  downloadSuccess: string;
  reissueAction: string;
  appealLabel: string;
  dueLabel: string;
  decisionReasonLabel: string;
  retainedHeading: string;
  activeCareHeading: string;
  ledgerHeading: string;
  copyPathLabel: string;
  copyStateLabel: string;
  ownerLabel: string;
  nextReviewLabel: string;
  statusLabels: Record<string, string>;
  kindLabels: Record<string, string>;
  copyPathLabels: Record<string, string>;
  copyStateLabels: Record<string, string>;
  a13NoBlindPurge: string;
  a13QueueHeading: string;
  a13HoldsHeading: string;
  a13RetentionHeading: string;
  a13AuditHeading: string;
  a13AuditNote: string;
  a13EmptyQueue: string;
  a13EmptyHolds: string;
  a13ReasonPlaceholder: string;
  approveAction: string;
  deferAction: string;
  rejectAction: string;
  activeVisitsTag: string;
  activeHoldsTag: string;
  createHoldHeading: string;
  resourceTypeLabel: string;
  resourceIdLabel: string;
  authorityRefLabel: string;
  scopeReasonLabel: string;
  reviewAtLabel: string;
  createHoldAction: string;
  releaseHoldAction: string;
  releaseReasonLabel: string;
  replayTombstonesAction: string;
  replayResultPrefix: string;
  d04PendingBadge: string;
  addRuleHeading: string;
  classLabel: string;
  purposeLabel: string;
  daysLabel: string;
  dispositionLabel: string;
  addRuleAction: string;
  validationReasonRequired: string;
  validationContactRequired: string;
  validationHoldFields: string;
}

const EN: PrivacyCopy = {
  skipToMain: "Skip to main content",
  switchLangLabel: "العربية",
  navPatient: "My privacy",
  navAdmin: "Privacy governance",
  tzCaption: "Cairo time · Africa/Cairo",
  p12Title: "Privacy & data rights",
  p12Lead: "Manage required and optional consents separately, correct your contact details without accepting marketing or reminders, or request an export or erasure.",
  a13Title: "Privacy & retention governance",
  a13Lead: "Review verified privacy requests, enforce scoped legal holds with mandatory review dates, inspect per-copy erasure ledgers, and replay restore tombstones.",
  loadingLabel: "Loading privacy records…",
  retryLabel: "Try again",
  requiredHeading: "Required core purposes",
  requiredNote: "Necessary to operate your account, bookings, privacy requests, and support.",
  optionalHeading: "Optional purposes",
  optionalNote: "Always optional. Withdrawing consent stops future sends immediately and never blocks contact corrections or bookings.",
  grantedBadge: "Granted",
  withdrawnBadge: "Withdrawn",
  grantAction: "Allow",
  withdrawAction: "Withdraw",
  correctionHeading: "Correct contact details",
  correctionNote: "Record an attributable correction to your phone or display name. Withdrawn optional consents remain untouched.",
  phoneLabel: "Phone number (international format, e.g. +2010…)",
  displayNameLabel: "Display name",
  reasonLabel: "Reason for correction",
  reasonHint: "Briefly explain what was incorrect so the change is attributable in your record.",
  submitCorrection: "Save contact correction",
  correctionSuccess: "Contact correction recorded and attributed to your account. Optional consent choices were preserved.",
  requestsHeading: "Export & erasure requests",
  requestsNote: "Requests are acknowledged with a due date and appeal route. Export downloads are single-use and expire within 24 hours.",
  requestExport: "Request data export",
  requestErasure: "Request account erasure",
  requestNoteLabel: "Optional context for reviewer",
  emptyRequests: "No privacy requests submitted yet.",
  stepUpTitle: "Fresh identity verification required",
  stepUpDesc: "Confirm your identity before submitting a sensitive request or reissuing an export download.",
  stepUpCodeLabel: "Verification code",
  stepUpSubmit: "Verify & continue",
  stepUpCancel: "Cancel",
  stepUpVerified: "Identity verified. You can continue your privacy request.",
  downloadOnce: "Download archive (one-time)",
  downloadHint: "Single-use link expires within 24 hours. Other people, internal notes, and security evidence are excluded.",
  downloadConsumed: "Archive already downloaded or expired — fresh verification required to reissue.",
  downloadSuccess: "Archive downloaded once and marked consumed.",
  reissueAction: "Reissue download (requires verification)",
  appealLabel: "Appeal or ask privacy support",
  dueLabel: "Due by",
  decisionReasonLabel: "Reviewer decision reason",
  retainedHeading: "Items retained under scoped legal hold",
  activeCareHeading: "Active care continuity",
  ledgerHeading: "Per-copy erasure ledger (7 paths)",
  copyPathLabel: "Copy path",
  copyStateLabel: "State",
  ownerLabel: "Owner",
  nextReviewLabel: "Next review",
  statusLabels: {
    submitted: "Acknowledged (awaiting review)",
    in_review: "In review",
    ready: "Ready — single-use download available",
    completed: "Completed",
    partially_completed: "Partially completed — legal hold active",
    deferred: "Deferred",
    rejected: "Rejected",
    withdrawn: "Withdrawn",
  },
  kindLabels: {
    export: "Data export",
    correction: "Contact correction",
    erasure: "Data erasure",
  },
  copyPathLabels: {
    live_db: "Live primary database",
    replicas: "Database replicas",
    search_indexes: "Search & retrieval indexes",
    delivery_queues: "Messaging & delivery queues",
    files: "Stored files & attachments",
    exports: "Generated export archives",
    backup_restore: "Backup & restore tombstones",
  },
  copyStateLabels: {
    erased: "Erased",
    restricted_by_hold: "Restricted by legal hold",
    replayed_denied: "Tombstone replayed & denied",
    released_eligible: "Hold released — eligible",
  },
  a13NoBlindPurge: "No immediate blind purge: every erasure decision requires a designated reviewer, explicit reason, scoped hold check, and per-copy ledger evidence.",
  a13QueueHeading: "Privacy review queue",
  a13HoldsHeading: "Scoped legal holds",
  a13RetentionHeading: "Retention rules & T17 tombstone replay",
  a13AuditHeading: "Privacy audit trail (PII-free)",
  a13AuditNote: "Records minimal actor, action, resource reference, decision and correlation ID — strictly excluding archive contents and raw contact PII.",
  a13EmptyQueue: "No privacy requests currently queued.",
  a13EmptyHolds: "No active legal holds.",
  a13ReasonPlaceholder: "Document lawful review reason (min 3 characters)",
  approveAction: "Authorize & apply",
  deferAction: "Defer",
  rejectAction: "Reject",
  activeVisitsTag: "Active visits",
  activeHoldsTag: "Active holds",
  createHoldHeading: "Place scoped legal hold",
  resourceTypeLabel: "Resource type",
  resourceIdLabel: "Resource UUID",
  authorityRefLabel: "Authority / case reference",
  scopeReasonLabel: "Scoped preservation reason",
  reviewAtLabel: "Mandatory review date (Cairo)",
  createHoldAction: "Place legal hold",
  releaseHoldAction: "Release hold & re-evaluate",
  releaseReasonLabel: "Release reason",
  replayTombstonesAction: "Replay restore tombstones (T17)",
  replayResultPrefix: "Tombstones replayed",
  d04PendingBadge: "D04 pending — production purge blocked",
  addRuleHeading: "Register provisional retention rule",
  classLabel: "Data class",
  purposeLabel: "Lawful purpose",
  daysLabel: "Retention days",
  dispositionLabel: "Disposition",
  addRuleAction: "Save retention rule",
  validationReasonRequired: "Enter a clear reason (at least 3 characters).",
  validationContactRequired: "Enter a phone number or display name to correct.",
  validationHoldFields: "Fill resource UUID, authority reference, scope reason, and a future review date.",
};

const AR: PrivacyCopy = {
  skipToMain: "انتقل إلى المحتوى الرئيسي",
  switchLangLabel: "English",
  navPatient: "خصوصيتي",
  navAdmin: "حوكمة الخصوصية",
  tzCaption: "توقيت القاهرة · Africa/Cairo",
  p12Title: "الخصوصية وحقوق البيانات",
  p12Lead: "تحكّم في الموافقات الأساسية والاختيارية بشكل منفصل، صحّح بيانات التواصل بدون قبول التذكيرات أو الرسائل الاختيارية، أو اطلب نسخة من بياناتك أو حذفها.",
  a13Title: "حوكمة الخصوصية والاحتفاظ بالبيانات",
  a13Lead: "راجع طلبات الخصوصية الموثّقة، طبّق الحجز القانوني المحدد بموعد مراجعة إلزامي، تابع سجل المسح لكل نسخة، وأعد تطبيق علامات الحذف بعد استعادة النسخ الاحتياطية.",
  loadingLabel: "جاري تحميل سجلات الخصوصية…",
  retryLabel: "حاول تاني",
  requiredHeading: "الأغراض الأساسية المطلوبة",
  requiredNote: "لازمة لتشغيل حسابك وحجز المواعيد ومعالجة طلبات الخصوصية والدعم.",
  optionalHeading: "الأغراض الاختيارية",
  optionalNote: "اختيارية بالكامل. سحب الموافقة يوقف الإرسال المستقبلي فوراً ولا يمنع تصحيح بياناتك أو حجز المواعيد.",
  grantedBadge: "مفعّلة",
  withdrawnBadge: "مسحوبة",
  grantAction: "تفعيل",
  withdrawAction: "سحب الموافقة",
  correctionHeading: "تصحيح بيانات التواصل",
  correctionNote: "سجّل تصحيحاً منسوباً لحسابك لرقم الموبايل أو الاسم بدون إعادة تفعيل أي موافقات اختيارية مسحوبة.",
  phoneLabel: "رقم الهاتف (بالصيغة الدولية مثل +2010…)",
  displayNameLabel: "الاسم المعروض",
  reasonLabel: "سبب التصحيح",
  reasonHint: "وضّح باختصار الخطأ المطلوب تصحيحه لتوثيقه في سجلك.",
  submitCorrection: "حفظ تصحيح البيانات",
  correctionSuccess: "تم حفظ تصحيح بيانات التواصل وتوثيقه باسم حسابك مع الإبقاء على اختياراتك للموافقات الاختيارية.",
  requestsHeading: "طلبات تصدير البيانات والمسح",
  requestsNote: "كل طلب يحصل على إشعار استلام وموعد استحقاق ومسار تظلّم. رابط التحميل للاستخدام مرة واحدة فقط وينتهي خلال 24 ساعة.",
  requestExport: "طلب نسخة من بياناتي",
  requestErasure: "طلب مسح بياناتي",
  requestNoteLabel: "ملاحظة اختيارية للمراجع",
  emptyRequests: "لا توجد طلبات خصوصية مقدمة حالياً.",
  stepUpTitle: "يلزم تأكيد هويتك من جديد",
  stepUpDesc: "أكّد هويتك قبل إرسال طلب حساس أو إعادة إصدار رابط تحميل جديد.",
  stepUpCodeLabel: "رمز التحقق",
  stepUpSubmit: "تأكيد والمتابعة",
  stepUpCancel: "إلغاء",
  stepUpVerified: "تم تأكيد هويتك بنجاح. يمكنك متابعة طلب الخصوصية الآن.",
  downloadOnce: "تحميل النسخة (مرة واحدة فقط)",
  downloadHint: "رابط لمرة واحدة ينتهي خلال 24 ساعة. تم استبعاد بيانات الآخرين والملاحظات الداخلية وأدلة الأمان.",
  downloadConsumed: "تم استخدام الرابط أو انتهت صلاحيته — يلزم تحقق جديد لإعادة الإصدار.",
  downloadSuccess: "تم تحميل النسخة مرة واحدة وتعطيل الرابط فوراً.",
  reissueAction: "إعادة إصدار الرابط (يتطلب تحقق جديد)",
  appealLabel: "تقديم تظلّم أو التواصل مع دعم الخصوصية",
  dueLabel: "موعد الاستحقاق",
  decisionReasonLabel: "سبب قرار المراجع",
  retainedHeading: "سجلات محفوظة بموجب حجز قانوني محدد",
  activeCareHeading: "استمرار الرعاية للمواعيد النشطة",
  ledgerHeading: "سجل المسح لكل نسخة (7 مسارات)",
  copyPathLabel: "مسار النسخة",
  copyStateLabel: "الحالة",
  ownerLabel: "المسؤول",
  nextReviewLabel: "المراجعة القادمة",
  statusLabels: {
    submitted: "تم الاستلام (بانتظار المراجعة)",
    in_review: "قيد المراجعة",
    ready: "جاهز — رابط تحميل لمرة واحدة متاح",
    completed: "مكتمل",
    partially_completed: "مكتمل جزئياً — يوجد حجز قانوني نشط",
    deferred: "مؤجل",
    rejected: "مرفوض",
    withdrawn: "مسحوب",
  },
  kindLabels: {
    export: "تصدير البيانات",
    correction: "تصحيح بيانات التواصل",
    erasure: "مسح البيانات",
  },
  copyPathLabels: {
    live_db: "قاعدة البيانات الرئيسية",
    replicas: "النسخ المتماثلة",
    search_indexes: "فهارس البحث والاسترجاع",
    delivery_queues: "طوابير الإشعارات والتذكيرات",
    files: "الملفات والمرفقات",
    exports: "أرشيفات التصدير السابقة",
    backup_restore: "علامات النسخ الاحتياطي والاستعادة",
  },
  copyStateLabels: {
    erased: "تم المسح",
    restricted_by_hold: "مقيّد بحجز قانوني",
    replayed_denied: "تم إعادة تطبيق علامة الحذف ومنع الوصول",
    released_eligible: "تم فك الحجز — مؤهل للمعالجة",
  },
  a13NoBlindPurge: "لا يوجد مسح فوري أعمى: كل قرار مسح يتطلب مراجعاً مختصاً وسبباً موثّقاً وفحص الحجز القانوني وسجل كل نسخة.",
  a13QueueHeading: "قائمة مراجعة طلبات الخصوصية",
  a13HoldsHeading: "الحجوزات القانونية المحددة",
  a13RetentionHeading: "قواعد الاحتفاظ وإعادة تطبيق علامات الحذف (T17)",
  a13AuditHeading: "سجل تدقيق الخصوصية (بدون بيانات شخصية)",
  a13AuditNote: "يحفظ فقط الفاعل والإجراء ومرجع السجل والقرار ورقم التتبع — بدون أي محتوى أرشيف أو بيانات تواصل.",
  a13EmptyQueue: "لا توجد طلبات خصوصية في قائمة المراجعة حالياً.",
  a13EmptyHolds: "لا توجد حجوزات قانونية نشطة.",
  a13ReasonPlaceholder: "وثّق سبب المراجعة القانونية (3 أحرف على الأقل)",
  approveAction: "اعتماد وتنفيذ",
  deferAction: "تأجيل",
  rejectAction: "رفض",
  activeVisitsTag: "مواعيد نشطة",
  activeHoldsTag: "حجوزات نشطة",
  createHoldHeading: "إضافة حجز قانوني محدد",
  resourceTypeLabel: "نوع السجل",
  resourceIdLabel: "معرّف السجل (UUID)",
  authorityRefLabel: "مرجع الجهة / القضية",
  scopeReasonLabel: "سبب الحفظ المحدد",
  reviewAtLabel: "موعد المراجعة الإلزامي (توقيت القاهرة)",
  createHoldAction: "تسجيل الحجز القانوني",
  releaseHoldAction: "فك الحجز وإعادة التقييم",
  releaseReasonLabel: "سبب فك الحجز",
  replayTombstonesAction: "إعادة تطبيق علامات الحذف (T17)",
  replayResultPrefix: "تمت إعادة تطبيق علامات الحذف",
  d04PendingBadge: "قرار D04 معلق — المسح الإنتاجي موقوف",
  addRuleHeading: "تسجيل قاعدة احتفاظ تجريبية",
  classLabel: "فئة البيانات",
  purposeLabel: "الغرض القانوني",
  daysLabel: "عدد أيام الاحتفاظ",
  dispositionLabel: "الإجراء النهائي",
  addRuleAction: "حفظ قاعدة الاحتفاظ",
  validationReasonRequired: "أدخل سبباً واضحاً (3 أحرف على الأقل).",
  validationContactRequired: "أدخل رقم الهاتف أو الاسم المطلوب تصحيحه.",
  validationHoldFields: "أكمل معرّف السجل ومرجع الجهة والسبب وموعد مراجعة مستقبلي.",
};

export function privacyCopy(locale: Locale): PrivacyCopy {
  return locale === "ar-EG" ? AR : EN;
}

export function formatCairoDateTime(iso: string | null | undefined, locale: Locale): string {
  if (!iso) return "—";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return new Intl.DateTimeFormat(locale, {
    timeZone: "Africa/Cairo",
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(parsed);
}
