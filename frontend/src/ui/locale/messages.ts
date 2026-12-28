export type Locale = "en-EG" | "ar-EG";
const en = {
  title: "CareDesk | Appointment workspace", language: "العربية", skip: "Skip to content",
  sample: "Interactive preview", staff: "Reception", patient: "Appointments", public: "Find a doctor", admin: "Oversight",
  navigation: "Workspace navigation", discovery: "Find a doctor", search: "Search by specialty", reset: "Clear filters", visits: "Visits",
  results: "Available clinicians", clinic: "CareDesk Garden Clinic", doctor: "Dr. Mariam Nasser", alternate: "Dr. Omar Nour",
  family: "Family medicine", dermatology: "Dermatology", verified: "Verified sample clinic", choose: "Choose a time",
  unavailable: "Unavailable", familyBranch: "Garden branch", otherBranch: "River branch", timezone: "Cairo time",
  review: "Review your appointment", visitDate: "Appointment date", fee: "Visit fee", location: "Clinic and branch",
  confirm: "Confirm sample visit", cancel: "Cancel", calendar: "Calendar", list: "Time list", expires: "Selection held until",
  pending: "Checking confirmation…", unknown: "Confirmation outcome unknown", check: "Check status", receipt: "Verified sample receipt",
  changed: "Updated terms. Review the new fee before confirming.", noEffect: "No appointment was created. Review before confirming again.",
  response: "Confirmation response", normal: "Matching receipt", timeout: "Timeout", wrong: "Mismatched receipt", newTerms: "Changed terms",
  noCharge: "Unavailable fee", samplePrice: "Sample fee", noSubmit: "Confirmation intents", demoControls: "Sample controls",
  branch: "Current branch", shift: "Morning shift", agenda: "Reception agenda", next: "Next arrival",
  queue: "Queue", evidence: "Evidence preview", balance: "Reconciliation", name: "Patient", time: "Time",
  status: "Status", actions: "Actions", waiting: "Waiting", arrived: "Arrived", edit: "Open visit",
  notes: "Visit note", save: "Save sample note", noteError: "Enter a sample note.", formError: "Correct this field",
  remove: "Remove sample row", close: "Close", keep: "Keep editing", discard: "Discard draft",
  discardQuestion: "Discard the sample draft?", saved: "Sample note saved", load: "Delay response",
  loadError: "Delay error", revoke: "Withdraw access", expire: "Expire session", logout: "Sign out", retry: "Retry",
  expired: "Session expired", signIn: "Reset sample session", offline: "You're offline", stale: "Workspace changed",
  empty: "No results", error: "Couldn't load results", loading: "Loading…", ready: "Ready", noMatch: "Try a different specialty.",
  notifications: "Notifications", handoff: "Human handoff", activity: "Activity", reporting: "Activity by day",
  chartTable: "View data table", chat: "Reception messages", handoffSample: "Sample handed to reception",
  demand: "Visits", period: "Day", readCases: "Response examples", audience: "Audience", purpose: "Purpose",
  audit: "Audit unavailable", denied: "Unavailable", deskTotal: "Sample visits today", history: "Appointments",
  none: "No effect", patientIntro: "Choose a visit and review your details before confirming.",
  deskIntro: "Review the next arrivals for the current branch.", adminIntro: "Review synthetic operational activity.",
  arrivals: "Arrival sequence", remaining: "remaining", reference: "Sample reference", menu: "Show navigation",
  map: "Display state", navigationSection: "Navigation", fieldHelp: "Use sample text only.", reviewIntro: "Check the time, branch and fee.",
  details: "Visit details", titlePatient: "Book an appointment", filters: "Specialty filters",
  phone: "Sample phone", password: "Sample password", show: "Show password", hide: "Hide password",
} as const;

const ar: Record<keyof typeof en, string> = {
  title: "كير ديسك | مساحة المواعيد", language: "English", skip: "انتقل إلى المحتوى",
  sample: "معاينة تفاعلية", staff: "الاستقبال", patient: "المواعيد", public: "ابحث عن طبيب", admin: "المتابعة",
  navigation: "التنقل في مساحة العمل", discovery: "ابحث عن طبيب", search: "ابحث حسب التخصص", reset: "امسح عوامل التصفية", visits: "الزيارات",
  results: "الأطباء المتاحون", clinic: "عيادة كير ديسك", doctor: "د. مريم ناصر", alternate: "د. عمر نور",
  family: "طب الأسرة", dermatology: "الأمراض الجلدية", verified: "عيادة تجريبية موثّقة", choose: "اختر موعدًا",
  unavailable: "غير متاح", familyBranch: "فرع الحديقة", otherBranch: "فرع النهر", timezone: "بتوقيت القاهرة",
  review: "راجع موعدك", visitDate: "تاريخ الموعد", fee: "رسوم الكشف", location: "العيادة والفرع",
  confirm: "أكّد الموعد التجريبي", cancel: "إلغاء", calendar: "التقويم", list: "قائمة المواعيد", expires: "الموعد محجوز مؤقتًا حتى",
  pending: "جارٍ التحقّق من التأكيد…", unknown: "نتيجة التأكيد غير معروفة", check: "تحقّق من الحالة", receipt: "إيصال تجريبي مؤكد",
  changed: "تغيّرت الشروط. راجع الرسوم الجديدة قبل التأكيد.", noEffect: "لم يُحجز موعد. راجع التفاصيل قبل التأكيد مجددًا.",
  response: "نتيجة التأكيد", normal: "إيصال مطابق", timeout: "انتهت مهلة الاتصال", wrong: "إيصال غير مطابق", newTerms: "شروط جديدة",
  noCharge: "الرسوم غير متاحة", samplePrice: "رسوم تجريبية", noSubmit: "محاولات التأكيد", demoControls: "خيارات المعاينة",
  branch: "الفرع الحالي", shift: "الفترة الصباحية", agenda: "جدول الاستقبال", next: "الوصول التالي",
  queue: "الدور", evidence: "معاينة المستند", balance: "مطابقة الحسابات", name: "المريض", time: "الوقت",
  status: "الحالة", actions: "الإجراءات", waiting: "في الانتظار", arrived: "وصل", edit: "افتح الزيارة",
  notes: "ملاحظة الزيارة", save: "احفظ الملاحظة التجريبية", noteError: "أدخل ملاحظة تجريبية.", formError: "صحّح هذا الحقل",
  remove: "أزل الصف التجريبي", close: "إغلاق", keep: "تابع التعديل", discard: "تجاهل المسودة",
  discardQuestion: "هل تريد تجاهل المسودة التجريبية؟", saved: "حُفظت الملاحظة التجريبية", load: "أخّر الرد",
  loadError: "أخّر رسالة الخطأ", revoke: "اسحب الصلاحية", expire: "أنه الجلسة", logout: "سجّل الخروج", retry: "أعد المحاولة",
  expired: "انتهت الجلسة", signIn: "أعد بدء الجلسة التجريبية", offline: "أنت غير متصل", stale: "تغيّرت مساحة العمل",
  empty: "لا توجد نتائج", error: "تعذّر تحميل النتائج", loading: "جارٍ التحميل…", ready: "جاهز", noMatch: "جرّب تخصصًا آخر.",
  notifications: "الإشعارات", handoff: "التحويل إلى الاستقبال", activity: "النشاط", reporting: "النشاط حسب اليوم",
  chartTable: "اعرض جدول البيانات", chat: "رسائل الاستقبال", handoffSample: "حُوّلت الحالة التجريبية إلى الاستقبال",
  demand: "الزيارات", period: "اليوم", readCases: "أمثلة الاستجابات", audience: "نوع المستخدم", purpose: "الغرض",
  audit: "سجل التدقيق غير متاح", denied: "غير متاح", deskTotal: "زيارات اليوم التجريبية", history: "المواعيد",
  none: "لم يُنفّذ الإجراء", patientIntro: "اختر موعدًا وراجع التفاصيل قبل التأكيد.",
  deskIntro: "راجع المواعيد التالية في الفرع الحالي.", adminIntro: "راجع نشاط التشغيل التجريبي.",
  arrivals: "ترتيب الوصول", remaining: "متبقي", reference: "الرقم المرجعي التجريبي", menu: "اعرض التنقل",
  map: "حالة العرض", navigationSection: "التنقل", fieldHelp: "استخدم نصًا تجريبيًا فقط.", reviewIntro: "تأكّد من الوقت والفرع والرسوم.",
  details: "تفاصيل الزيارة", titlePatient: "احجز موعدًا", filters: "تصفية حسب التخصص",
  phone: "رقم هاتف تجريبي", password: "كلمة مرور تجريبية", show: "أظهر كلمة المرور", hide: "أخفِ كلمة المرور",
};

export const messages = { "en-EG": en, "ar-EG": ar };
export type Copy = Record<keyof typeof en, string>;
export type Message = keyof Copy;
export const direction = (locale: Locale) => locale === "ar-EG" ? "rtl" : "ltr";

const visits: Record<ReturnType<Intl.PluralRules["select"]>, string> = {
  zero: "لا توجد زيارات", one: "زيارة واحدة", two: "زيارتان", few: "{n} زيارات", many: "{n} زيارة", other: "{n} زيارة",
};

const countFormatters: Record<Locale, Intl.NumberFormat> = {
  "en-EG": new Intl.NumberFormat("en-EG"),
  "ar-EG": new Intl.NumberFormat("ar-EG"),
};

const pluralRules: Record<Locale, Intl.PluralRules> = {
  "en-EG": new Intl.PluralRules("en-EG"),
  "ar-EG": new Intl.PluralRules("ar-EG"),
};

export function visitCount(locale: Locale, count: number): string {
  const number = countFormatters[locale].format(count);
  const category = pluralRules[locale].select(count);
  if (locale === "en-EG") return category === "one" ? `${number} visit` : `${number} visits`;
  return visits[category].replace("{n}", number);
}
