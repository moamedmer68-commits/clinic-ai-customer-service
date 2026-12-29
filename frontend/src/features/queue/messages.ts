import type { Locale } from "../../ui/locale/messages";

const en = {
  brand: "CareDesk",
  waiting: "Waiting list", waitingEntries: "Your entries", live: "Live turn", notifications: "Notifications", staff: "Queue updates",
  language: "العربية", loading: "Checking the latest status", refresh: "Refresh",
  stale: "Updates interrupted", staleDetail: "Refresh to check your current status.",
  unavailable: "This update is unavailable. Refresh or contact the desk.",
  skip: "Skip to content", visit: "Return to visit", profile: "Patient home", search: "Find a clinic visit",
  scope: "Open this page from a branch visit or the clinic desk.", join: "Join waiting list",
  earliest: "Earliest Cairo time", latest: "Latest Cairo time", invalidTime: "Choose valid and unambiguous Cairo times.",
  emptyWaiting: "You have no entries for this branch.", offerBy: "Review by", review: "Review appointment",
  reviewOnlyHint: "Accepting an offer opens booking review; it does not confirm an appointment automatically.",
  decline: "Decline offer", leave: "Leave waiting list", localTime: "Cairo time",
  noTurn: "Your queue number appears after the desk checks you in.", ahead: "People ahead",
  number: "Your queue number", asOf: "Updated", status: "Status", noEstimate: "Wait estimate unavailable",
  queued: "Queued", offered: "Offer available", accepted: "Review opened", expired: "Expired",
  declined: "Declined", left: "Left", waitingState: "Waiting", called: "Called", serving: "In service", done: "Complete",
  delivered: "Delivered", skipped: "Skipped", exhausted: "Attempts exhausted", failed: "Unconfirmed",
  waitlist_offer: "An appointment is available to review", queue_delay: "The desk posted a delay update",
  visit_reminder: "Upcoming clinic visit", credential_expiry: "A credential is due for renewal",
  emptyInbox: "No notifications", read: "Mark as read", readStatus: "Read", unreadLabel: "Unread",
  lockScreenNotice: "External notices use generic text and omit appointment details on lock screens.",
  preferences: "Channel preferences", purpose: "Purpose", channel: "Channel", reminders: "Visit reminders",
  clinic_updates: "Clinic updates", in_app: "In-app", sms: "SMS", email: "Email", web_push: "Web push",
  quietStart: "Quiet hours start", quietEnd: "Quiet hours end", enabled: "Receive notifications",
  verified: "Verified test destination", unverified: "A verified destination is required", save: "Save preferences",
  saved: "Preferences saved", matching: "Match a released appointment", slot: "Released slot reference",
  match: "Match waiting list", match_offered: "One eligible patient received an offer.", match_already_offered: "This time already has an open offer.",
  match_none: "No eligible entry for this time.", notices: "Delivery status", simulate: "Run simulated delivery",
  queueDesk: "Clinic waiting room", supportDesk: "Staff inbox", prepare: "Prepare reminders",
  prepared: "Reminder check complete.", prepareDelay: "Queue delay notice", submitDelay: "Queue notice",
  delayQueued: "Delay notice check complete.", noQueue: "No current turns", attempts: "Attempts",
  opaqueQueueHint: "Pseudonymous queue numbers only — patient names are hidden.",
  delayLabel: "Delay", minutesUnit: "min",
  exhaustedHint: "Check status with the desk before contacting the patient.",
  reason_ack_unknown: "Awaiting delivery reconciliation",
  reason_unconfirmed_delivery: "Prior attempt unconfirmed — no resend sent",
  reason_simulated_rejection: "Simulated delivery rejected after bounded retries",
  reason_authorization_or_visit_changed: "Suppressed after opt-out or visit change",
};

const ar: typeof en = {
  brand: "كير دِسك",
  waiting: "قائمة الانتظار", waitingEntries: "طلباتك", live: "دورك الآن", notifications: "الإشعارات", staff: "تحديثات الانتظار",
  language: "English", loading: "بنتحقق من آخر تحديث", refresh: "تحديث",
  stale: "التحديثات اتقطعت", staleDetail: "حدّث الصفحة عشان تعرف حالتك الحالية.",
  unavailable: "التحديث ده مش متاح. حدّث الصفحة أو تواصل مع الاستقبال.",
  skip: "انتقل للمحتوى", visit: "العودة للزيارة", profile: "الصفحة الرئيسية للمريض", search: "ابحث عن موعد في العيادة",
  scope: "افتح الصفحة دي من موعد في الفرع أو من شاشة الاستقبال.", join: "انضم لقائمة الانتظار",
  earliest: "أقرب وقت بتوقيت القاهرة", latest: "آخر وقت بتوقيت القاهرة", invalidTime: "اختار أوقات واضحة وصحيحة بتوقيت القاهرة.",
  emptyWaiting: "مفيش طلبات انتظار ليك في الفرع ده.", offerBy: "راجع قبل", review: "راجع الموعد",
  reviewOnlyHint: "قبول العرض بيفتح مراجعة الموعد فقط، ومبيأكدش الحجز تلقائيًا.",
  decline: "ارفض العرض", leave: "اخرج من قائمة الانتظار", localTime: "توقيت القاهرة",
  noTurn: "رقم دورك هيظهر بعد ما الاستقبال يسجّل وصولك.", ahead: "عدد اللي قبلك",
  number: "رقم دورك", asOf: "آخر تحديث", status: "الحالة", noEstimate: "تقدير الانتظار مش متاح",
  queued: "في الانتظار", offered: "فيه عرض متاح", accepted: "تم فتح مراجعة الموعد", expired: "انتهى",
  declined: "مرفوض", left: "خرج من القائمة", waitingState: "في الانتظار", called: "تم النداء", serving: "داخل الكشف", done: "مكتمل",
  delivered: "وصل", skipped: "تم تخطي الإرسال", exhausted: "انتهت المحاولات", failed: "الوصول غير مؤكد",
  waitlist_offer: "فيه موعد متاح للمراجعة", queue_delay: "الاستقبال نشر تحديث عن التأخير",
  visit_reminder: "زيارة قريبة في العيادة", credential_expiry: "فيه اعتماد قرب ميعاد تجديده",
  emptyInbox: "مفيش إشعارات", read: "علّم كمقروء", readStatus: "مقروء", unreadLabel: "غير مقروء",
  lockScreenNotice: "الإشعارات الخارجية بتستخدم نص عام ومبتعرضش تفاصيل الموعد على شاشة القفل.",
  preferences: "تفضيلات القنوات", purpose: "الغرض", channel: "القناة", reminders: "تذكير بالزيارة",
  clinic_updates: "تحديثات العيادة", in_app: "داخل التطبيق", sms: "رسالة نصية", email: "إيميل", web_push: "إشعارات المتصفح",
  quietStart: "بداية وقت الهدوء", quietEnd: "نهاية وقت الهدوء", enabled: "استلام الإشعارات",
  verified: "وجهة اختبار متحقَّق منها", unverified: "لازم التحقق من الوجهة أولًا", save: "احفظ التفضيلات",
  saved: "تم حفظ التفضيلات", matching: "مطابقة موعد اتفرغ", slot: "مرجع الموعد المتاح",
  match: "طابق قائمة الانتظار", match_offered: "اتبعت عرض لمريض واحد مستوفي الشروط.",
  match_already_offered: "فيه عرض مفتوح للوقت ده.", match_none: "مفيش طلب مناسب للوقت ده.",
  notices: "حالة التوصيل", simulate: "شغّل محاكاة الإرسال", queueDesk: "انتظار العيادة",
  supportDesk: "صندوق الاستقبال", prepare: "جهّز التذكيرات", prepared: "تمت مراجعة التذكيرات.",
  prepareDelay: "إشعار تأخير الدور", submitDelay: "جهّز إشعار التأخير", delayQueued: "تمت مراجعة إشعار التأخير.",
  noQueue: "مفيش أدوار دلوقتي", attempts: "المحاولات",
  opaqueQueueHint: "أرقام أدوار فقط — أسماء المرضى مخفية.",
  delayLabel: "تأخير", minutesUnit: "دقيقة",
  exhaustedHint: "راجع الحالة مع الاستقبال قبل التواصل مع المريض.",
  reason_ack_unknown: "بانتظار التحقق من حالة الإرسال السابق",
  reason_unconfirmed_delivery: "المحاولة السابقة غير مؤكدة — لم يتم إعادة الإرسال",
  reason_simulated_rejection: "فشل التوصيل بعد استنفاد المحاولات المحددة",
  reason_authorization_or_visit_changed: "تم الإيقاف بعد سحب الموافقة أو تغيير الزيارة",
};

export const queueCopy = (locale: Locale) => locale === "ar-EG" ? ar : en;
export type QueueCopy = typeof en;

export function reasonText(reason: string | null | undefined, copy: QueueCopy): string | null {
  if (!reason) return null;
  const key = `reason_${reason}` as keyof QueueCopy;
  return key in copy ? copy[key] : null;
}

export function cairoTime(value: string, locale: Locale) {
  return new Intl.DateTimeFormat(locale, {
    timeZone: "Africa/Cairo", month: "short", day: "numeric", hour: "numeric", minute: "2-digit",
  }).format(new Date(value));
}
