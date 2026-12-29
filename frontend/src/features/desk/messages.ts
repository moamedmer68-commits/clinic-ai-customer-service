import type { Locale } from "../../ui/locale/messages";

export function formatEgp(minor: number, locale: Locale, currency = "EGP"): string {
  const major = minor / 100;
  const formatted = new Intl.NumberFormat(locale, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(major);
  return locale === "ar-EG" ? `${formatted} ج.م.` : `${currency} ${formatted}`;
}

export function formatSignedEgp(minor: number, locale: Locale, currency = "EGP"): string {
  const sign = minor < 0 ? "−" : minor > 0 ? "+" : "";
  return `${sign}${formatEgp(Math.abs(minor), locale, currency)}`;
}

export function formatCairoTime(iso: string | null | undefined, locale: Locale): string {
  if (!iso) return "—";
  try {
    return new Intl.DateTimeFormat(locale, {
      timeZone: "Africa/Cairo",
      hour: "2-digit",
      minute: "2-digit",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

export function formatCairoDateTime(iso: string | null | undefined, locale: Locale): string {
  if (!iso) return "—";
  try {
    return new Intl.DateTimeFormat(locale, {
      timeZone: "Africa/Cairo",
      weekday: "short",
      day: "numeric",
      month: "short",
      hour: "2-digit",
      minute: "2-digit",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

export function shiftCopy(locale: Locale) {
  const ar = locale === "ar-EG";
  return {
    ar,
    skipToContent: ar ? "انتقل إلى محتوى الشيفت" : "Skip to shift workspace",
    switchLang: ar ? "English" : "العربية",
    cairoZone: ar ? "توقيت القاهرة · Africa/Cairo" : "Cairo time · Africa/Cairo",
    refresh: ar ? "تحديث" : "Refresh",
    loading: ar ? "جاري تحميل بيانات الشيفت…" : "Loading shift workspace…",
    backToDesk: ar ? "العودة لمكتب الاستقبال" : "Back to reception desk",
    nav: {
      today: ar ? "مكتب الاستقبال" : "Reception desk",
      book: ar ? "حجز هاتف / حضور" : "Phone / walk-in",
      patients: ar ? "دليل المرضى" : "Patient directory",
      queue: ar ? "غرفة الانتظار" : "Waiting room",
      doctor: ar ? "أجندة الطبيب" : "Doctor agenda",
      payments: ar ? "تحصيل الكاش" : "Cash collection",
      close: ar ? "إغلاق اليوم" : "Daily close",
    },
    roles: {
      clinic_owner: ar ? "مالك العيادة" : "Clinic owner",
      clinic_manager: ar ? "مدير فرع" : "Branch manager",
      receptionist: ar ? "استقبال" : "Receptionist",
      doctor: ar ? "طبيب" : "Doctor",
      accountant: ar ? "محاسب" : "Accountant",
    } as Record<string, string>,
    statuses: {
      held: ar ? "حجز مؤقت" : "Held",
      confirmed: ar ? "مؤكد" : "Confirmed",
      checked_in: ar ? "حضر للاستقبال" : "Checked in",
      in_service: ar ? "داخل الكشف" : "In service",
      completed: ar ? "تم الكشف" : "Completed",
      cancelled: ar ? "ملغي" : "Cancelled",
      no_show: ar ? "لم يحضر" : "No-show",
      expired: ar ? "منتهي" : "Expired",
      rescheduled: ar ? "تم نقله" : "Rescheduled",
      waiting: ar ? "في الانتظار" : "Waiting",
      called: ar ? "تم النداء" : "Called",
      serving: ar ? "قيد الكشف" : "Serving",
      done: ar ? "انتهى" : "Done",
      left: ar ? "غادر" : "Left",
      issued: ar ? "مستحقة" : "Issued",
      paid: ar ? "مدفوعة" : "Paid",
      void: ar ? "ملغاة" : "Void",
      captured: ar ? "تم التحصيل" : "Captured",
      refunded: ar ? "مسترد" : "Refunded",
      interim: ar ? "لقطة مؤقتة" : "Interim snapshot",
      pending_approval: ar ? "بانتظار اعتماد مستقل" : "Pending independent approval",
      closed: ar ? "مغلق ومعتمد" : "Closed & locked",
    } as Record<string, string>,
    sources: {
      online: ar ? "حجز إلكتروني" : "Online",
      phone: ar ? "مكالمة هاتفية" : "Phone call",
      walk_in: ar ? "حضور مباشر" : "Walk-in",
      assisted: ar ? "بمساعدة" : "Assisted",
    } as Record<string, string>,
    today: {
      title: ar ? "مكتب استقبال الفرع" : "Branch reception desk",
      subtitle: ar
        ? "ابحث داخل الفرع، سجّل الوصول بلوحة المفاتيح، وأصدر رقم انتظار واحد لكل زيارة."
        : "Search within this branch, check arrivals in by keyboard, and issue one queue number per visit.",
      searchLabel: ar ? "بحث بالاسم أو الهاتف أو رقم الحجز" : "Search name, phone, or reference",
      searchPlaceholder: ar ? "مثال: 01005551234 أو CD-..." : "e.g. 01005551234 or CD-...",
      kpiConfirmed: ar ? "بانتظار الوصول" : "Expected",
      kpiCheckedIn: ar ? "حضر / انتظار" : "Waiting",
      kpiInService: ar ? "داخل الكشف" : "In service",
      kpiCompleted: ar ? "اكتمل الكشف" : "Completed",
      kbdHint: ar
        ? "اختصارات لوحة المفاتيح: الأسهم للتنقل بين الصفوف، Enter لتسجيل حضور الصف المحدد."
        : "Keyboard: Arrow keys move rows, Enter checks in the selected confirmed arrival.",
      colTime: ar ? "الوقت" : "Time",
      colPatient: ar ? "المريض" : "Patient",
      colDoctor: ar ? "الطبيب" : "Doctor",
      colSource: ar ? "المصدر" : "Source",
      colStatus: ar ? "الحالة" : "Status",
      colQueue: ar ? "الدور" : "Queue",
      colActions: ar ? "الإجراءات" : "Actions",
      checkIn: ar ? "تسجيل حضور" : "Check in",
      checkingIn: ar ? "جاري التسجيل…" : "Checking in…",
      openVisit: ar ? "إدارة الزيارة" : "Manage visit",
      collect: ar ? "تحصيل" : "Collect",
      newArrival: ar ? "تسجيل مكالمة / حضور" : "Book call / walk-in",
      emptyTitle: ar ? "لا توجد زيارات مطابقة اليوم" : "No matching visits for this shift",
      emptyDesc: ar ? "سجّل مكالمة هاتفية أو حضور مباشر لبدء اليوم." : "Record a phone call or walk-in arrival to get started.",
      checkedInNotice: (name: string, token: string) =>
        ar ? `تم تسجيل حضور ${name} وإصدار الدور ${token}.` : `Checked in ${name} with queue number ${token}.`,
    },
    book: {
      title: ar ? "حجز مكالمة هاتفية أو حضور مباشر" : "Telephone or walk-in booking",
      subtitle: ar
        ? "الأرقام المشتركة تظل لأشخاص منفصلين دائماً ولا يتم دمجها تلقائياً."
        : "Shared phone numbers always stay distinct people and are never auto-merged.",
      doctorBlockedTitle: ar ? "إنشاء سجل مريض مؤقت غير متاح لدور الطبيب" : "Provisional patient creation is blocked for doctor role",
      doctorBlockedDesc: ar
        ? "اطلب من الاستقبال تسجيل المريض المؤقت داخل الفرع قبل تأكيد الحجز."
        : "Ask branch reception to register provisional patients before confirming a booking.",
      lookupPhone: ar ? "رقم الهاتف للبحث داخل الفرع" : "Branch phone lookup",
      lookupAction: ar ? "بحث في الفرع" : "Search branch",
      distinctMatches: (n: number) =>
        ar ? `تم العثور على ${n} ملفات منفصلة بنفس الرقم — اختر الشخص الصحيح أو أنشئ ملفاً جديداً:` : `Found ${n} distinct records for this phone — select one or create a separate person:`,
      useExisting: ar ? "اختيار هذا الملف" : "Use this person",
      createNewTitle: ar ? "أو تسجيل شخص جديد منفصل في الفرع" : "Or register a separate new person in this branch",
      displayName: ar ? "اسم المريض" : "Patient name",
      phone: ar ? "رقم الهاتف" : "Phone number",
      source: ar ? "قناة الحجز" : "Arrival source",
      slotLabel: ar ? "اختر الموعد المتاح" : "Choose available slot",
      readBackTitle: ar ? "مراجعة وإعادة قراءة بيانات الحجز قبل التأكيد" : "Read back and confirm details",
      readBackCheckbox: ar
        ? "تمت إعادة قراءة الوقت والطبيب ورسوم الكشف للمريض وتأكيد الموافقة."
        : "Read back time, clinician, and fee to the patient and received confirmation.",
      confirmBook: ar ? "تأكيد الحجز" : "Confirm booking",
      bookingBusy: ar ? "جاري تأكيد الحجز…" : "Confirming booking…",
      createdSuccess: (ref: string) =>
        ar ? `تم تأكيد الحجز بنجاح برقم مرجعي ${ref}.` : `Booking confirmed with reference ${ref}.`,
    },
    patients: {
      title: ar ? "دليل مرضى الفرع" : "Branch patient directory",
      subtitle: ar
        ? "يعرض فقط المرضى المصرح بهم داخل هذا الفرع. لا يتم دمج أصحاب نفس الهاتف أبداً."
        : "Scoped strictly to authorized patients in this branch. Shared phone numbers are never auto-merged.",
      searchQuery: ar ? "الاسم أو الرقم المرجعي" : "Name or local ref",
      searchPhone: ar ? "رقم الهاتف" : "Phone",
      searchButton: ar ? "بحث" : "Search",
      neverMergeBanner: ar
        ? "سياسة الفصل: الأشخاص الذين يشاركون نفس رقم الهاتف يظهرون بسجلات منفصلة تماماً."
        : "Identity policy: People sharing the same phone number remain separate records and are never merged.",
      branchVisits: (n: number) => (ar ? `${n} زيارات في الفرع` : `${n} branch visits`),
      provisional: ar ? "ملف مؤقت" : "Provisional",
      verified: ar ? "حساب موثق" : "Verified",
      emptyTitle: ar ? "لا توجد نتائج في هذا الفرع" : "No patients found in this branch",
      emptyDesc: ar ? "عدّل البحث أو سجّل مريضاً جديداً من شاشة الحجز." : "Refine your query or register a new arrival in Phone / walk-in.",
    },
    queue: {
      title: ar ? "غرفة الانتظار والدور اليومي" : "Waiting room queue",
      subtitle: ar
        ? "نداء محمي ضد التزامن يتقدم برقم واحد فقط. العرض العام يخفي الهوية الكاملة للمريض."
        : "Concurrency-safe calling advances one ticket at a time. Public display hides full patient identity.",
      staffView: ar ? "عرض المكتب" : "Staff view",
      publicView: ar ? "شاشة الانتظار العامة (مجهولة الهوية)" : "Public screen (pseudonymous)",
      publicPrivacyNotice: ar
        ? "وضع الشاشة العامة مفعل — تظهر أرقام الدور فقط بدون أسماء أو هواتف."
        : "Public screen active — displays pseudonymous queue numbers only with zero patient names or phones.",
      callNext: ar ? "نداء الرقم" : "Call ticket",
      markDelay: ar ? "تأخير 10 دقائق" : "Mark +10m delay",
      markLeft: ar ? "غادر الانتظار" : "Mark left",
      delayBadge: (m: number) => (ar ? `تأخير ${m} د` : `+${m} min delay`),
      emptyTitle: ar ? "غرفة الانتظار خالية حالياً" : "Waiting room is currently clear",
      emptyDesc: ar ? "تظهر أرقام الدور فور تسجيل وصول المرضى في مكتب الاستقبال." : "Queue tickets appear automatically as arrivals check in at reception.",
    },
    doctor: {
      title: ar ? "أجندة الطبيب" : "Doctor agenda",
      subtitle: ar
        ? "تعرض زياراتك المسندة في هذا الفرع فقط. مواعيد العيادات الأخرى تظهر كأوقات مشغولة مبهمة."
        : "Shows only visits assigned to you at this branch. Other clinics appear strictly as opaque busy intervals.",
      nextPatient: ar ? "المريض التالي" : "Next patient",
      assignedList: ar ? "زياراتك المسندة اليوم" : "Your assigned visits today",
      busyTitle: ar ? "فترات انشغال في عيادات أخرى (مبهمة)" : "Other-clinic busy intervals (opaque)",
      busyDesc: ar
        ? "لا يتم عرض أي أسماء عيادات أو تفاصيل مرضى من عيادات أخرى."
        : "Zero foreign clinic names or patient details are disclosed.",
      busyLabel: ar ? "وقت مشغول في عيادة أخرى" : "Busy at another clinic",
      busyEmpty: ar ? "لا توجد فترات انشغال في عيادات أخرى اليوم." : "No other-clinic busy blocks today.",
      startVisit: ar ? "بدء الكشف" : "Start visit",
      completeVisit: ar ? "إنهاء الكشف" : "Complete visit",
    },
    visit: {
      title: ar ? "إدارة الزيارة" : "Visit operations",
      subtitle: ar
        ? "تظهر فقط الإجراءات المسموح بها لدورك الحالي مع حماية الإصدار If-Match."
        : "Only transitions permitted for your role are shown, protected by If-Match revision checks.",
      separationNotice: ar
        ? "فصل الصلاحيات: الاستقبال يسجل الحضور فقط؛ الطبيب المعين وحده يبدأ وينهي الكشف."
        : "Separation of duties: Reception handles arrival only; only the assigned doctor may start and complete care.",
      startVisit: ar ? "بدء الكشف (داخل العيادة)" : "Start visit (in service)",
      completeVisit: ar ? "إنهاء الكشف" : "Complete visit",
      checkIn: ar ? "تسجيل حضور وإصدار دور" : "Check in & issue queue #",
      markNoShow: ar ? "تسجيل عدم حضور (بعد 15 د)" : "Mark no-show (after 15m)",
      cancelLabel: ar ? "إلغاء استثنائي قبل الكشف (سبب إلزامي)" : "Exceptional pre-service cancellation (reason required)",
      cancelPlaceholder: ar ? "مثال: patient_emergency_left" : "e.g. patient_emergency_left",
      cancelAction: ar ? "تنفيذ الإلغاء الاستثنائي" : "Cancel visit",
      collectAction: ar ? "تحصيل الكاش" : "Collect cash",
      timeline: ar ? "سجل انتقالات الزيارة" : "Visit transition timeline",
      staleTitle: ar ? "تغيرت حالة الزيارة في جهاز آخر" : "Visit changed elsewhere",
      staleReload: ar ? "إعادة تحميل أحدث نسخة" : "Reload latest version",
    },
    cash: {
      title: ar ? "تحصيل الكاش والفواتير" : "Cash collection & invoices",
      subtitle: ar
        ? "إعادة المحاولة بنفس مفتاح العملية تعيد نفس الإيصال بدون تكرار. الكاش منفصل عن التسوية الإلكترونية."
        : "Retries with the same key return the identical single receipt. Branch cash is distinct from online settlement.",
      channelCash: ar ? "درج الكاش بالفرع" : "Branch cash drawer",
      channelOnline: ar ? "تسوية إلكترونية (016)" : "Online settlement (016)",
      issueInvoice: ar ? "إصدار فاتورة للزيارة" : "Issue invoice",
      amountDue: ar ? "المتبقي" : "Balance due",
      amountPaid: ar ? "المدفوع" : "Paid",
      collectorRef: ar ? "مرجع المحصل الفريد" : "Unique collector reference",
      collectAmount: ar ? "المبلغ بالجنيه (مثال 200.00)" : "Amount in EGP (e.g. 200.00)",
      collectButton: ar ? "تسجيل تحصيل الكاش" : "Record cash payment",
      retrySafeNotice: (receiptNo: string, replayed: boolean) =>
        replayed
          ? (ar ? `إعادة محاولة آمنة: تم إرجاع نفس الإيصال ${receiptNo} بدون تكرار.` : `Idempotent retry returned identical receipt ${receiptNo} — no duplicate charge.`)
          : (ar ? `تم إصدار إيصال الكاش ${receiptNo}.` : `Cash receipt ${receiptNo} recorded.`),
      openReceipt: ar ? "عرض وطباعة الإيصال" : "View & print receipt",
    },
    receipt: {
      title: ar ? "الإيصال والاسترداد" : "Receipt & refunds",
      print: ar ? "طباعة الإيصال" : "Print receipt",
      reprintSafe: ar
        ? "إعادة الطباعة لا تُنشئ أي قيد مالي جديد."
        : "Reprinting never posts a new financial event.",
      collector: ar ? "المحصل" : "Collector",
      method: ar ? "وسيلة الدفع" : "Method",
      reference: ar ? "المرجع" : "Reference",
      totalPaid: ar ? "الإجمالي المحصل" : "Total captured",
      refunded: ar ? "المسترد" : "Refunded",
      refundable: ar ? "الرصيد القابل للاسترداد" : "Refundable balance",
      refundHeading: ar ? "تسجيل استرداد نقدي" : "Record cash refund",
      refundAmount: ar ? "قيمة الاسترداد بالجنيه" : "Refund amount (EGP)",
      refundReason: ar ? "سبب الاسترداد" : "Refund reason",
      refundAction: ar ? "تأكيد الاسترداد" : "Confirm refund",
      overRefundGuard: ar
        ? "قيمة الاسترداد تتجاوز الرصيد المتبقي القابل للاسترداد."
        : "Refund amount exceeds the remaining refundable balance.",
    },
    close: {
      title: ar ? "إغلاق الدرج اليومي والمطابقة" : "Daily cash drawer close",
      subtitle: ar
        ? "المتوقع = الكاش المحصل − الاستردادات النقدية − المصروفات المسجلة. أي فرق يتطلب سبباً واعتماداً مستقلاً."
        : "Expected = captured cash − cash refunds − posted expenses. Any variance requires a reason and independent step-up approval.",
      captured: ar ? "إجمالي الكاش المحصل" : "Captured cash",
      refunds: ar ? "الاستردادات النقدية" : "Cash refunds",
      expenses: ar ? "المصروفات النقدية" : "Cash expenses",
      expected: ar ? "الرصيد المتوقع بالدرج" : "Expected drawer",
      countedLabel: ar ? "المبلغ المعدود فعلياً بالجنيه" : "Physical counted cash (EGP)",
      varianceLabel: ar ? "الفرق (الفعلي − المتوقع)" : "Variance (actual − expected)",
      balancedText: ar ? "الدرج متوازن تماماً (صفر قروش غير مفسرة)." : "Drawer balanced (zero unexplained minor units).",
      mismatchText: (signed: string, minor: number) =>
        ar
          ? `فرق في الدرج بمقدار ${signed} (${minor} قرش) — يلزم إدخال سبب واضح واعتماد من مراجع مختلف بتحقق ثنائي حديث.`
          : `Drawer variance of ${signed} (${minor} minor units) — requires explanation and independent fresh-MFA approver.`,
      reasonLabel: ar ? "تفسير فرق الدرج (إلزامي عند وجود فرق)" : "Variance explanation (required when non-zero)",
      submitClose: ar ? "تقديم إغلاق اليوم" : "Submit daily close",
      expenseHeading: ar ? "تسجيل مصروف نقدي من الدرج" : "Record cash expense",
      expenseCategory: ar ? "التصنيف" : "Category",
      expenseReason: ar ? "البيان" : "Reason",
      expenseAmount: ar ? "المبلغ بالجنيه" : "Amount (EGP)",
      expenseAction: ar ? "تسجيل المصروف" : "Post cash expense",
      approvalHeading: ar ? "اعتماد فرق الدرج (مراجع مستقل + تحقق ثنائي)" : "Independent variance approval (fresh MFA)",
      selfApprovalBlocked: ar
        ? "لا يمكن لمن قدّم الإغلاق اعتماد الفرق بنفسه. يجب تسجيل دخول مراجع آخر مصرح له."
        : "Self-approval is blocked. A different authorized manager, owner, or accountant with fresh MFA must approve.",
      approvalReason: ar ? "ملاحظة الاعتماد المستقل" : "Independent approval note",
      approveAction: ar ? "اعتماد وإقفال الدرج نهائياً" : "Approve & lock drawer",
      lockedBanner: ar
        ? "تم إغلاق الدرج واعتماده نهائياً — التقرير للقراءة فقط ولا يمكن تعديل الإيصالات."
        : "Daily drawer is closed and locked — read-only final report. Captured receipts cannot be altered.",
      receptionBlocked: ar
        ? "صلاحية إغلاق الدرج مقتصرة على المالك أو مدير الفرع أو المحاسب فقط."
        : "Daily close is restricted to clinic owner, branch manager, or accountant.",
    },
  };
}
