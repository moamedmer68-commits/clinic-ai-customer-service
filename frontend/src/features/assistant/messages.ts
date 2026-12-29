import type { Locale } from "../../ui/locale/messages";

export function formatEgp(amountMinor: number, locale: Locale): string {
  const major = amountMinor / 100;
  const formatted = new Intl.NumberFormat(locale === "ar-EG" ? "ar-EG" : "en-EG", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(major);
  return locale === "ar-EG" ? `${formatted} ج.م` : `${formatted} EGP`;
}

export function formatCairoDateTime(iso: string, locale: Locale): string {
  try {
    return new Intl.DateTimeFormat(locale === "ar-EG" ? "ar-EG" : "en-EG", {
      timeZone: "Africa/Cairo",
      dateStyle: "medium",
      timeStyle: "short",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

export function assistantCopy(locale: Locale) {
  const ar = locale === "ar-EG";
  return {
    ar,
    skipToContent: ar ? "انتقل إلى المحتوى الرئيسي" : "Skip to main content",
    toggleLanguage: ar ? "English" : "العربية",
    nav: {
      chat: ar ? "مساعد الاستقبال" : "Reception assistant",
      chats: ar ? "محادثاتي" : "My conversations",
      settings: ar ? "إعدادات المساعد" : "AI receptionist",
      knowledge: ar ? "قاعدة المعرفة" : "Clinic knowledge",
      handoffs: ar ? "طلبات التحويل" : "Handoff queue",
    },
    p09: {
      title: ar ? "مساعد استقبال العيادة" : "Clinic reception assistant",
      subtitle: ar
        ? "إجابات معتمدة من العيادة وأسعار ومواعيد فعلية بتوقيت القاهرة (Africa/Cairo)."
        : "Approved clinic answers with live EGP fees and Cairo (Africa/Cairo) availability.",
      boundaryTitle: ar
        ? "مساعدة إدارية فقط — ليست استشارة طبية"
        : "Administrative assistance only — not medical advice",
      boundaryBody: ar
        ? "المساعد لا يقدم تشخيصاً أو وصفات أدوية أو فرزاً طبياً. للطوارئ اتصل فوراً على 123."
        : "This assistant does not diagnose symptoms, prescribe medicine, or provide medical triage. For emergencies call 123 immediately.",
      clinicPicker: ar ? "اختر العيادة" : "Select clinic",
      currentClinic: ar ? "العيادة الحالية" : "Current clinic",
      clinicsUnavailable: ar ? "تعذر تحميل دليل العيادات." : "Could not load the clinic directory.",
      noClinics: ar ? "لا توجد عيادات منشورة في الدليل حالياً." : "The directory has no published clinics right now.",
      branchPicker: ar ? "الفرع" : "Branch",
      allBranches: ar ? "كل الفروع النشطة" : "All active branches",
      sortLabel: ar ? "ترتيب الخيارات (X09)" : "Sort preference (X09)",
      sortRelevance: ar ? "الأكثر صلة" : "Relevance",
      sortPrice: ar ? "أقل سعر كشف حالي" : "Lowest live EGP fee",
      sortEarliest: ar ? "أقرب موعد متاح" : "Earliest live slot",
      manualBook: ar ? "الحجز اليدوي المباشر" : "Direct manual booking",
      requestStaff: ar ? "تحدث مع موظف الاستقبال" : "Request clinic staff",
      directSupport: ar ? "افتح الدعم المباشر" : "Open direct support",
      clinicSwitched: ar
        ? "تم تغيير العيادة وبدء محادثة مستقلة جديدة. تم إلغاء أي مقترحات سابقة ولا تنتقل أي تفاصيل من العيادة الأخرى."
        : "Clinic changed — started a fresh isolated thread. Any prior clinic proposals were invalidated and zero prior turns carry over.",
      composerLabel: ar ? "رسالتك لاستقبال العيادة" : "Your message to clinic reception",
      composerPlaceholder: ar
        ? "مثال: عن سعر الكشف بكرة في فرع الزمالك"
        : "Example: What is tomorrow's consultation fee at Zamalek branch?",
      send: ar ? "إرسال" : "Send",
      sending: ar ? "جاري التحقق..." : "Checking...",
      emptyThread: ar
        ? "اسأل عن سعر الكشف أو المواعيد المتاحة أو سياسات العيادة المعتمدة، أو اختر الحجز اليدوي في أي وقت."
        : "Ask about live consultation fees, real slot availability, or approved clinic policies — or use direct booking anytime.",
      sourcePrefix: ar ? "مصدر معتمد" : "Approved source",
      proposalTitle: ar ? "مراجعة المقترح قبل التنفيذ" : "Review proposal before confirmation",
      proposalHint: ar
        ? "هذا المقترح لا يحجز الموعد تلقائياً وينتهي خلال 5 دقائق. لن يتم أي تغيير إلا بعد تأكيدك الصريح."
        : "This proposal does not hold or book the slot and expires within 5 minutes. No change occurs until you explicitly confirm.",
      confirmAction: ar ? "تأكيد وتنفيذ عبر نظام الحجز" : "Confirm via booking authority",
      declineAction: ar ? "رفض المقترح فقط" : "Decline proposal only",
      editAction: ar ? "تعديل (إلغاء المقترح)" : "Edit (invalidate proposal)",
      handoffRefLabel: ar ? "رقم حالة الدعم المسجّلة" : "Persisted support case number",
      handoffWaiting: ar
        ? "بانتظار مراجعة موظف العيادة — لم يرد موظف بعد."
        : "Pending human clinic review — no staff reply yet.",
      fallbackPhoneLabel: ar ? "هاتف الاستقبال المعتمد" : "Approved clinic reception phone",
      selectCandidate: ar ? "اختيار" : "Select",
      quickFee: ar ? "عن سعر الكشف بكرة" : "Tomorrow's fee",
      quickEarliest: ar ? "أقرب موعد متاح" : "Earliest live slot",
      quickHours: ar ? "مواعيد العمل" : "Working hours",
    },
    p10: {
      title: ar ? "سجل المحادثات" : "Conversation history",
      subtitle: ar
        ? "محادثاتك الخاصة مرتبطة بكل عيادة على حدة. يمكنك فتح أي محادثة أو حذف سجلك الخاص."
        : "Your private conversations, strictly isolated per clinic. Open a thread or delete your own history.",
      newThread: ar ? "بدء محادثة جديدة" : "Start new conversation",
      open: ar ? "فتح المحادثة" : "Open thread",
      delete: ar ? "حذف السجل" : "Delete history",
      confirmDelete: ar ? "تأكيد الحذف النهائي" : "Confirm permanent delete",
      cancel: ar ? "إلغاء" : "Cancel",
      empty: ar ? "لا توجد محادثات محفوظة بعد." : "No saved conversations yet.",
      messagesCount: (n: number) => (ar ? `${n} رسالة` : `${n} messages`),
      pendingBadge: ar ? "مقترح معلق" : "Pending proposal",
    },
    c07: {
      title: ar ? "إعدادات مساعد الاستقبال (C07)" : "AI receptionist settings (C07)",
      subtitle: ar
        ? "إعدادات معتمدة ومؤرخة بالإصدارات لكل عيادة بدون أي تعليمات مخفية أو مفاتيح سرية."
        : "Versioned, owner-approved clinic controls — no raw prompt code, secrets, or external tool URLs.",
      manualNotice: ar
        ? "تعطيل المساعد أو انتهاء الحد اليومي يُبقي الحجز اليدوي المباشر والدعم البشري متاحين بالكامل."
        : "Disabling the assistant or reaching the daily budget ceiling keeps manual booking and human support 100% available.",
      enabledLabel: ar ? "تفعيل مساعد الاستقبال لهذه العيادة" : "Enable reception assistant for this clinic",
      proposalsLabel: ar ? "السماح بتجهيز مقترحات الحجز والتعديل (تتطلب تأكيد المريض)" : "Allow gated booking/move proposals (explicit patient approval required)",
      languagesLabel: ar ? "اللغات المفعّلة" : "Enabled languages",
      hoursLabel: ar ? "ساعات الدعم البشري" : "Staffed support hours",
      phoneLabel: ar ? "رقم التواصل المعتمد عند الأعطال" : "Approved fallback contact phone",
      handoffTargetLabel: ar ? "فريق التحويل المعتمد" : "Escalation target queue",
      toneLabel: ar ? "الأسلوب" : "Response tone",
      toneWarm: ar ? "ودي ورسمي" : "Warm formal",
      toneConcise: ar ? "مختصر ومحايد" : "Concise neutral",
      spendLabel: ar ? "الحد اليومي للتكلفة (ميكرو دولار)" : "Daily spend ceiling (micro-USD)",
      save: ar ? "حفظ إصدار معتمد جديد" : "Save approved version",
      saving: ar ? "جاري الحفظ..." : "Saving...",
      saved: ar ? "تم حفظ الإصدار المعتمد بنجاح." : "Approved configuration version saved.",
      previewTitle: ar ? "معاينة خاصة للموظفين (بدون حفظ محادثة مريض)" : "Private staff preview (no patient record written)",
      previewPlaceholder: ar ? "اكتب سؤالاً لتجربة الرد المعتمد..." : "Enter a test question against approved knowledge...",
      runPreview: ar ? "تشغيل المعاينة" : "Run preview",
      openKnowledge: ar ? "فتح قاعدة المعرفة (C08)" : "Open clinic knowledge (C08)",
      todayCost: ar ? "استهلاك اليوم" : "Today's usage",
    },
    c08: {
      title: ar ? "إدارة معرفة العيادة (C08)" : "Clinic knowledge management (C08)",
      subtitle: ar
        ? "المسودات تخضع لفحص الأمان وتتطلب اعتماد مراجع مستقل قبل النشر. السحب يزيل المقاطع فوراً."
        : "Drafts undergo automated safety scanning and require an independent reviewer to publish. Withdrawal purges derived chunks immediately.",
      draftSection: ar ? "إنشاء مسودة مستند جديد" : "Draft a new knowledge document",
      sourceKey: ar ? "المعرّف الثابت للمصدر" : "Source key",
      docTitle: ar ? "عنوان المصدر المعتمد" : "Document title",
      docLocale: ar ? "لغة المستند" : "Document language",
      docBranch: ar ? "نطاق الفرع" : "Branch scope",
      clinicWide: ar ? "كل فروع العيادة" : "Clinic-wide (all branches)",
      docContent: ar ? "النص الإداري المعتمد (بدون نصائح طبية أو بيانات شخصية)" : "Reviewed administrative content (no clinical advice or PII)",
      submitDraft: ar ? "حفظ كمسودة للمراجعة" : "Save draft for review",
      filterStatus: ar ? "تصفية بالحالة" : "Filter status",
      allStatuses: ar ? "الكل" : "All",
      publish: ar ? "اعتماد ونشر مستقل" : "Approve & publish",
      withdraw: ar ? "سحب فوري وإزالة المقاطع" : "Withdraw & purge chunks",
      draftOnlyHint: ar ? "صلاحية المسودة فقط — النشر يتطلب مدير/مالك مستقل." : "Draft-only role — independent owner/manager approval required to publish.",
      selfReviewBlocked: ar ? "لا يمكنك اعتماد مسودتك الخاصة — مطلوب مراجع مستقل." : "Independent reviewer required — you cannot approve your own draft.",
      chunksCount: (n: number) => (ar ? `${n} مقطع مفهرس` : `${n} indexed chunks`),
      statusLabels: {
        draft: ar ? "مسودة" : "Draft",
        published: ar ? "منشور ومفعّل" : "Published",
        withdrawn: ar ? "مسحوب" : "Withdrawn",
        rejected: ar ? "مرفوض" : "Rejected",
      },
    },
    r05: {
      title: ar ? "قائمة طلبات التحويل البشري (R05)" : "Staff handoff queue (R05)",
      subtitle: ar
        ? "الحالات المسجّلة فعلياً من المساعد. الاستلام يسجل المسؤول ولا يدّعي إرسال إشعار للمريض."
        : "Durable cases escalated from reception. Acknowledgment records ownership without claiming patient notification.",
      acknowledge: ar ? "استلام الحالة" : "Acknowledge",
      resolve: ar ? "إغلاق كمحلولة" : "Mark resolved",
      status: {
        pending: ar ? "بانتظار الاستلام" : "Pending",
        acknowledged: ar ? "تم الاستلام" : "Acknowledged",
        resolved: ar ? "تم الحل" : "Resolved",
        cancelled: ar ? "ملغاة" : "Cancelled",
      },
      empty: ar ? "لا توجد حالات تحويل معلقة حالياً." : "No pending handoff cases right now.",
      notNotifiedNote: ar
        ? "ملاحظة: تسجيل الاستلام لا يعني إخطار المريض تلقائياً — تواصل مع المريض عبر القناة المعتمدة."
        : "Note: Acknowledging records owner assignment only and does not claim automatic patient notification.",
    },
  };
}
