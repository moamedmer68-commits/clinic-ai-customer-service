import type { Locale } from "../../ui/locale/messages";

const en = {
  language: "العربية", skip: "Skip to schedule", choose: "Choose a workplace", switch: "Change workplace", signOut: "Sign out",
  calendar: "Schedule calendar", hours: "Working hours", closures: "Emergency closures", slots: "Choose a visit time",
  readOnly: "This is a live view of published availability.", advisory: "Choosing a time does not reserve it.",
  slotChosen: "Time selected. Availability may change.", cairo: "Cairo time", zone: "Time zone", clinic: "Workplace",
  date: "Visit date", load: "Show times", loading: "Checking availability…", noSlots: "No times available on this date.",
  unavailable: "Could not load the schedule. Refresh to check again.", denied: "This workplace or operation is unavailable.",
  signedOut: "Sign in again to continue.", noWorkplaces: "You have no available workplaces.",
  stale: "The schedule changed. Refresh it before applying changes.", conflict: "This time is unavailable. Review another interval.",
  invalid: "Check the highlighted time fields and try again.", unknown: "The result is uncertain. Check the latest schedule before repeating.",
  refresh: "Refresh schedule", retryOriginal: "Retry the previous request", doctor: "Doctor", service: "Visit type", day: "Day", opens: "From", closes: "Until",
  startDate: "Effective from", endDate: "Effective until", addRule: "Add working period", removeRule: "Remove period",
  saveHours: "Publish working hours", saved: "Working hours published.", working: "Working…", cancel: "Cancel", close: "Close",
  exceptions: "Schedule exceptions", kind: "Change type", ordinary: "Closure", extra: "Extra hours", emergency: "Emergency closure",
  reason: "Reason", operational: "Operational change", holiday: "Holiday", starts: "Starts (local)", ends: "Ends (local)",
  review: "Review change", reviewClosure: "Review closure", impact: "Affected visits", confirmChange: "Apply change",
  confirmClosure: "Close branch", committed: "Schedule change recorded.", reviewLatest: "Review the updated impact before confirming.",
  reopen: "Review reopening", confirmReopen: "Reopen future inventory", reopening: "Reopen future inventory?",
  reopenHint: "Current hours and conflicts will be checked. Existing visit records stay in place.", reopened: "Future inventory reopened.",
  records: "Recorded closures", none: "No recorded closures.", cases: "Visits requiring follow-up", owner: "Responsible staff",
  notification: "Notification status", closed: "Closed", open: "Reopened", noRules: "No published working periods.",
  offset: "UTC offset", fold: "This local time occurs twice. Choose its UTC offset.", noScope: "Open this visit from its clinic listing.",
  selected: "Selected time", weekdays: ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
} as const;

const ar: { [K in keyof typeof en]: K extends "weekdays" ? readonly string[] : string } = {
  language: "English", skip: "انتقل إلى الجدول", choose: "اختر مكان العمل", switch: "غيّر مكان العمل", signOut: "تسجيل الخروج",
  calendar: "جدول المواعيد", hours: "ساعات العمل", closures: "الإغلاق الطارئ", slots: "اختر موعد الزيارة",
  readOnly: "يعرض هذا الجدول المواعيد المنشورة حاليًا.", advisory: "اختيار الموعد لا يحجزه.",
  slotChosen: "تم اختيار الوقت. قد تتغير الإتاحة.", cairo: "بتوقيت القاهرة", zone: "المنطقة الزمنية", clinic: "مكان العمل",
  date: "تاريخ الزيارة", load: "عرض المواعيد", loading: "جارٍ التحقق من الإتاحة…", noSlots: "مفيش مواعيد متاحة في اليوم ده.",
  unavailable: "تعذر تحميل الجدول. حدّث الصفحة للتحقق من جديد.", denied: "مكان العمل أو الإجراء غير متاح.",
  signedOut: "سجّل الدخول مرة أخرى للمتابعة.", noWorkplaces: "مفيش أماكن عمل متاحة لحسابك.",
  stale: "الجدول اتغيّر. حدّثه قبل تطبيق التغييرات.", conflict: "الفترة دي مش متاحة. راجع فترة تانية.",
  invalid: "راجع حقول الوقت المحددة وحاول تاني.", unknown: "النتيجة غير مؤكدة. تحقق من الجدول قبل تكرار الإجراء.",
  refresh: "تحديث الجدول", retryOriginal: "إعادة المحاولة بنفس الطلب", doctor: "الطبيب", service: "نوع الزيارة", day: "اليوم", opens: "من", closes: "إلى",
  startDate: "يسري من", endDate: "يسري حتى", addRule: "إضافة فترة عمل", removeRule: "حذف الفترة",
  saveHours: "نشر ساعات العمل", saved: "تم نشر ساعات العمل.", working: "جارٍ التنفيذ…", cancel: "إلغاء", close: "إغلاق",
  exceptions: "استثناءات الجدول", kind: "نوع التغيير", ordinary: "إغلاق", extra: "ساعات إضافية", emergency: "إغلاق طارئ",
  reason: "السبب", operational: "تغيير تشغيلي", holiday: "عطلة", starts: "البداية (بالتوقيت المحلي)", ends: "النهاية (بالتوقيت المحلي)",
  review: "مراجعة التغيير", reviewClosure: "مراجعة الإغلاق", impact: "الزيارات المتأثرة", confirmChange: "تطبيق التغيير",
  confirmClosure: "إغلاق الفرع", committed: "تم تسجيل تغيير الجدول.", reviewLatest: "راجع الأثر المحدّث قبل التأكيد.",
  reopen: "مراجعة إعادة الفتح", confirmReopen: "إعادة إتاحة المواعيد القادمة", reopening: "هل تريد إعادة إتاحة المواعيد القادمة؟",
  reopenHint: "سيتم التحقق من الساعات الحالية والتعارضات. تُحفظ سجلات الزيارات الحالية.", reopened: "أُعيدت إتاحة المواعيد القادمة.",
  records: "الإغلاقات المسجلة", none: "مفيش إغلاقات مسجلة.", cases: "زيارات تحتاج إلى متابعة", owner: "الموظف المسؤول",
  notification: "حالة الإشعار", closed: "مغلق", open: "أُعيد فتحه", noRules: "مفيش فترات عمل منشورة.",
  offset: "فرق التوقيت عن UTC", fold: "الوقت المحلي ده بيتكرر. اختر فرق التوقيت عن UTC.", noScope: "افتح الزيارة من صفحة العيادة.",
  selected: "الوقت المختار", weekdays: ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"],
};

export const copyFor = (locale: Locale) => locale === "ar-EG" ? ar : en;
export const label = (labels: { ar: string; en: string }, locale: Locale) => locale === "ar-EG" ? labels.ar : labels.en;
export const instant = (time: string, zone: string, locale: Locale) =>
  new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short", timeZone: zone }).format(new Date(time));
export const clock = (time: string, locale: Locale) => new Intl.DateTimeFormat(locale, {
  timeStyle: "short", timeZone: "UTC",
}).format(new Date("2000-01-01T" + time));
export const today = () => new Intl.DateTimeFormat("en-CA", { timeZone: "Africa/Cairo", dateStyle: "short" }).format(new Date());

const status: Record<string, [string, string]> = {
  held: ["Held", "حجز مؤقت"], confirmed: ["Confirmed", "مؤكد"], checked_in: ["Checked in", "وصل إلى العيادة"],
  started: ["In service", "الزيارة بدأت"], in_service: ["In service", "الزيارة بدأت"],
  pending: ["Pending", "قيد الانتظار"], queued: ["Queued", "في قائمة الإرسال"],
  contact: ["Contact the patient", "تواصل مع المريض"], preserve_started: ["Continue active care", "استمر في الزيارة الجارية"],
  review: ["Review with clinic staff", "راجع الحالة مع فريق العيادة"],
};
export function statusText(value: string, locale: Locale) {
  return status[value]?.[locale === "ar-EG" ? 1 : 0] ?? (locale === "ar-EG" ? "تحتاج إلى مراجعة" : "Needs review");
}
