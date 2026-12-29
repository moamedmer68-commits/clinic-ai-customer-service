import type { Locale } from "../../ui/locale/messages";

export function formatCairoDateTime(iso: string | null | undefined, locale: Locale): string {
  if (!iso) return "—";
  try {
    return new Intl.DateTimeFormat(locale, {
      timeZone: "Africa/Cairo",
      day: "2-digit",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

export function supportCopy(locale: Locale) {
  const ar = locale === "ar-EG";
  return {
    ar,
    skipToContent: ar ? "انتقل إلى المحتوى الرئيسي" : "Skip to main content",
    switchLang: ar ? "English" : "العربية",
    workspaceLabel: ar ? "حوكمة الدعم والتشغيل" : "Support & Pilot Governance",
    cairoZone: ar ? "توقيت القاهرة (Africa/Cairo)" : "Cairo time (Africa/Cairo)",
    loading: ar ? "جاري تحميل البيانات..." : "Loading records...",
    refresh: ar ? "تحديث" : "Refresh",
    retry: ar ? "إعادة المحاولة" : "Retry",
    nav: {
      staffGroup: ar ? "مكتب العيادة" : "Clinic Desk",
      adminGroup: ar ? "إشراف المنصة للتجربة" : "Pilot Oversight",
      handoffs: ar ? "قائمة التحويلات (R05)" : "Handoff Queue (R05)",
      activity: ar ? "نشاط الفرع (R06)" : "Branch Activity (R06)",
      inbox: ar ? "الإشعارات الداخلية (R07)" : "Internal Notices (R07)",
      overview: ar ? "نظرة عامة للمنصة (A01)" : "Platform Overview (A01)",
      support: ar ? "الدعم والشكاوى (S01)" : "Support & Complaints (S01)",
      health: ar ? "الصحة والتنبيهات (A11)" : "Health & Alerts (A11)",
      settings: ar ? "الإعدادات والمفاتيح (A10)" : "Flags & Settings (A10)",
      users: ar ? "الحسابات المقنّعة (A04)" : "Masked Accounts (A04)",
      audit: ar ? "سجل التدقيق (A12)" : "Audit Trail (A12)",
    },
    statuses: {
      pending: ar ? "محفوظ — قيد الاستلام" : "Saved",
      acknowledged: ar ? "تم الاستلام" : "Acknowledged",
      resolved: ar ? "تم الحل" : "Resolved",
      cancelled: ar ? "ملغي" : "Cancelled",
      saved: ar ? "تم الحفظ" : "Saved",
      queued: ar ? "بانتظار الإرسال" : "Queued",
      delivered: ar ? "تم التسليم" : "Delivered",
      failed: ar ? "تعذر الإشعار" : "Delivery failed",
      exhausted: ar ? "توقف الإرسال" : "Delivery exhausted",
      skipped: ar ? "تم التجاهل" : "Suppressed",
      urgent: ar ? "عاجل (15 دقيقة)" : "Urgent (15m SLA)",
      routine: ar ? "عادي (يوم عمل)" : "Routine (1 working day)",
      operational: ar ? "يعمل بصورة طبيعية" : "Operational",
      degraded: ar ? "متوقف / متأثر" : "Degraded",
      warning: ar ? "تنبيه تشغيلي" : "Warning",
      masked: ar ? "مقنّع — بدون صلاحية حقول" : "Masked",
      granted: ar ? "صلاحية مؤقتة نشطة" : "Scoped grant active",
      overdue: ar ? "متأخر عن الموعد" : "Overdue",
    } as Record<string, string>,
    handoffs: {
      title: ar ? "قائمة التحويلات وحالات الدعم" : "Handoff & Support Queue",
      subtitle: ar
        ? "كل حالة تُحفظ برقم متابعة ومسؤول محدد وموعد استجابة قبل إرسال أي إشعار. الاستلام وحده لا يعني التواصل مع المريض."
        : "Every case is persisted with a durable reference, named owner, and due time before dispatching notices. Acknowledgment alone never claims patient contact.",
      fallbackHeading: ar ? "التواصل المباشر المعتمد وساعات العمل" : "Approved direct fallback contact & staffed hours",
      intakeTitle: ar ? "تسجيل حالة دعم بدون المساعد الآلي" : "Log support handoff (works with AI offline)",
      summaryLabel: ar ? "ملخص الحالة المختصر (بدون نسخ محادثة كاملة)" : "Minimal handoff summary (no raw transcript)",
      summaryPlaceholder: ar ? "مثال: تعذر إتمام الحجز أثناء توقف الدردشة — المريض يطلب تأكيد موعد الغد" : "e.g. Booking attempt failed while chat was offline — patient needs confirmation",
      priorityLabel: ar ? "الأولوية" : "Priority",
      submitBtn: ar ? "حفظ الحالة وتعيين مسؤول" : "Save case & assign owner",
      escalateBtn: ar ? "تصعيد الحالات المتأخرة لمدير الشيفت" : "Escalate overdue to shift manager",
      empty: ar ? "لا توجد حالات معلّقة في هذا الفرع حالياً." : "No pending handoff cases in this branch.",
      noContactClaim: ar
        ? "لم يُسجَّل تواصل مع المريض بعد — لا توجد إثباتات تسليم"
        : "No patient contact claimed yet — no verified delivery evidence",
      contactVerified: ar ? "تم توثيق التواصل مع المريض" : "Verified patient contact recorded",
      ackBtn: ar ? "تأكيد الاستلام (بدون ادعاء تواصل)" : "Acknowledge (does not claim contact)",
      resolveBtn: ar ? "إغلاق كـ تم الحل" : "Resolve case",
      recordContactBtn: ar ? "توثيق اتصال هاتفي بالمريض" : "Record verified phone contact",
      reassignLabel: ar ? "تحويل المسؤولية" : "Reassign owner",
      repliesHeading: ar ? "سجل الردود والملاحظات" : "Correspondence & internal notes",
      internalBadge: ar ? "ملاحظة داخلية للفريق فقط — مخفية عن المريض" : "Internal staff note — hidden from patient",
      requesterBadge: ar ? "رد مرئي للمريض" : "Patient-visible reply",
      replyInputLabel: ar ? "إضافة رد أو ملاحظة" : "Add reply or note",
      audienceLabel: ar ? "الجمهور المصرح له" : "Audience",
      audienceRequester: ar ? "رد للمريض (مرئي في التسلسل)" : "Patient-visible reply",
      audienceInternal: ar ? "ملاحظة داخلية (مخفية عن المريض)" : "Private internal staff note",
      sendReplyBtn: ar ? "حفظ الرد" : "Save entry",
      ownerLabel: ar ? "المسؤول" : "Owner",
      dueLabel: ar ? "الموعد المستهدف" : "Due by",
      escalatedLabel: ar ? "تم التصعيد إلى" : "Escalated to",
    },
    supportDesk: {
      title: ar ? "منصة الدعم والشكاوى (S01)" : "Support & Complaints Governance (S01)",
      subtitle: ar
        ? "تبدأ شكاوى المنصة مقنّعة افتراضياً. عرض حقول العيادة يتطلب صلاحية مؤقتة بحد أقصى 30 دقيقة وموافقة مستقلة بالتحقق الثنائي وتُلغى فوراً عند الإغلاق أو تغيير المسؤول."
        : "Support cases start strictly masked. Field-level access requires an independent MFA-approved grant (max 30 min) on an active clinic case and revokes immediately upon close, reassignment, or withdrawal.",
      maskedBanner: ar
        ? "العرض الحالي مقنّع لحماية خصوصية المرضى — لا يمكن فتح بيانات المريض أو الموعد بدون صلاحية مؤقتة نشطة ومعتمدة."
        : "This case view is masked — patient identity, appointment reference, and replies stay hidden until an active independently approved support grant is present.",
      grantActiveBanner: ar
        ? "صلاحية مؤقتة نشطة لحقول محددة فقط — تُلغى تلقائياً عند الإغلاق أو التحويل أو السحب."
        : "Temporary field-level grant active — automatically revoked on ticket closure, reassignment, or manual withdrawal.",
      grantFormTitle: ar ? "طلب / اعتماد صلاحية دعم مؤقتة (حتى 30 دقيقة)" : "Issue temporary scoped support grant (max 30 min)",
      operatorLabel: ar ? "معرّف موظف الدعم المستفيد" : "Support operator user ID",
      ttlLabel: ar ? "المدة بالدقائق (1 – 30)" : "Duration in minutes (1–30)",
      reasonLabel: ar ? "سبب الوصول المؤقت" : "Written justification",
      grantBtn: ar ? "اعتماد صلاحية مستقلة" : "Approve scoped grant",
      revokeBtn: ar ? "سحب الصلاحية فوراً" : "Revoke grant now",
      closeCaseBtn: ar ? "إغلاق الحالة وإلغاء الصلاحيات" : "Close case & revoke grants",
      noCases: ar ? "لا توجد حالات دعم معيّنة حالياً." : "No support cases assigned right now.",
    },
    activity: {
      title: ar ? "سجل نشاط الفرع المصرح به (R06)" : "Sanitized Branch Activity (R06)",
      subtitle: ar
        ? "سجل للقراءة فقط يعرض الإجراءات والأدوار والأوقات بدون نصوص محادثات أو أسرار."
        : "Read-only authorized activity timeline strictly excluding raw chats and secrets.",
      empty: ar ? "لا توجد أحداث مسجلة في النطاق المحدد." : "No activity events recorded in this scope.",
    },
    notices: {
      title: ar ? "الإشعارات والتنبيهات الداخلية (R07)" : "Internal Branch Notices (R07)",
      subtitle: ar
        ? "تنبيهات التحويل والتصعيد وحالة التسليم. يُمنع الموظف المسحوبة صلاحيته من متابعة أي تنبيه قديم فوراً."
        : "Branch handoff alerts, escalations, and delivery outcomes. Revoked staff are denied immediately on the next access.",
      ackBtn: ar ? "تأكيد القراءة" : "Acknowledge",
      acked: ar ? "تم التأكيد" : "Acknowledged",
      empty: ar ? "جميع الإشعارات محدّثة." : "All caught up — no pending notices.",
    },
    overview: {
      title: ar ? "نظرة عامة للمنصة التجريبية (A01)" : "Pilot Platform Overview (A01)",
      subtitle: ar
        ? "مؤشرات إجمالية مقنّعة فقط لمتابعة التجربة — بدون أي صفوف مرضى أو نصوص محادثات."
        : "Masked aggregate operational indicators for pilot oversight — zero patient rows or prompts.",
      pendingVerifications: ar ? "طلبات اعتماد معلّقة" : "Pending approvals",
      activeClinics: ar ? "عيادات نشطة" : "Active clinics",
      openCases: ar ? "حالات دعم مفتوحة" : "Open support cases",
      overdueCases: ar ? "حالات متأخرة عن الموعد" : "Overdue SLA cases",
      failedDeliveries: ar ? "إشعارات تعذر إرسالها" : "Failed deliveries",
      activeGrants: ar ? "صلاحيات دعم مؤقتة نشطة" : "Active support grants",
      openPrivacy: ar ? "طلبات خصوصية مفتوحة" : "Open privacy requests",
      linkedHeading: ar ? "روابط مسارات الحوكمة القائمة (بدون تكرار الكتّاب)" : "Integrated governance surfaces (reusing owning modules)",
    },
    health: {
      title: ar ? "صحة الخدمات والتنبيهات (A11)" : "Service Health & Alerts (A11)",
      subtitle: ar
        ? "يميز بوضوح بين توقف المساعد الآلي وتوقف الحجز الأساسي، بدون أي سجلات تحتوي على أسرار."
        : "Distinguishes AI assistant outages from core booking authority availability, with zero secret-bearing logs.",
      aiOfflineNotice: ar
        ? "المساعد الآلي متوقف حالياً، ولكن محرك الحجز المباشر واستلام الحالات اليدوي يعملان بصورة طبيعية."
        : "AI assistant is degraded, while direct booking authority and staffed support intake remain operational.",
    },
    controls: {
      flagsTitle: ar ? "إدارة مفاتيح التشغيل الآمن (A10)" : "Controlled Feature Flags (A10)",
      flagsSubtitle: ar
        ? "مفتاح الإيقاف العام للمنصة له الأولوية دائماً. ممنوع إدخال أي أسرار، والتغييرات الحساسة تتطلب موافقة مستقلة."
        : "Platform kill switch always wins. No secrets in flag fields; unsafe changes require independent fresh-MFA approval.",
      usersTitle: ar ? "ملخص الحسابات المقنّعة (A04)" : "Masked Platform Accounts (A04)",
      usersSubtitle: ar
        ? "عرض مقنّع للحالة والجلسات والصلاحيات النشطة بدون قراءة كلمات مرور أو تصعيد ذاتي."
        : "Masked account summary referencing 003/004 without reading credentials or permitting self-elevation.",
      auditTitle: ar ? "سجل التدقيق المنقّح (A12)" : "Redacted Platform Audit Trail (A12)",
      auditSubtitle: ar
        ? "وصول فريق الدعم لسجل التدقيق يتطلب صلاحية مؤقتة نشطة مرتبطة بحالة عيادة محددة."
        : "Platform support access to redacted audit metadata requires an active scoped temporary grant.",
    },
  };
}
