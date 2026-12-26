# Capability policy · proposed default grants

Read with [tenant resolution](MULTI_TENANCY.md). A grant is an upper bound. All unlisted actions deny. Each role needs a live identity and matching audience. Only published directory reads are anonymous.

SA platform super admin · PS platform support · O clinic owner · M clinic manager · D doctor · R receptionist · F accountant · P patient. **–** deny, **G** platform metadata, **C** own clinic within assigned scope, **B** assigned branch, **D** assigned doctor and visit only, **S** self, **T** temporary approved support fields only, **A** de-identified aggregate, **V** verified delegation if explicitly granted. A plus requires recent MFA and an independent approver. Read and write grants are separate even when shown together.

|Resource and permission|SA|PS|O|M|D|R|F|P|
|---|---|---|---|---|---|---|---|---|
|Read published directory and availability|S|S|S|S|S|S|S|S|
|Own credentials, sessions and recovery|S|S|S|S|S|S|S|S|
|Patient profile, export and erasure intake|–|–|–|–|–|–|–|S|
|Submit facility application as founder|–|–|S|S|S|S|S|S|
|Submit or edit own professional credentials|–|–|S|S|S|S|S|S|
|Approve clinic or doctor evidence|G|–|–|–|–|–|–|–|
|Suspend platform account or clinic|G+|–|–|–|–|–|–|–|
|Clinic and branch profile edit|–|–|C|B|–|–|–|–|
|Private roster.read|–|–|C|B|B|B|B|–|
|Invite or revoke non-owner staff|–|–|C|B|–|–|–|–|
|Transfer ownership, grant manager|–|–|C+|–|–|–|–|–|
|Set offering, duration, follow-up fee|–|–|C|B|D|–|–|–|
|Schedule hours and exceptions|–|–|C|B|D|–|–|–|
|Bulk closure and affected visit review|–|–|C|B|D|–|–|–|
|View appointment list and minimum patient link|–|T|C|B|D|B|–|S/V|
|New booking, move and cancel with policy|–|–|C|B|D|B|–|S/V|
|Register provisional walk-in or phone patient|–|–|C|B|–|B|–|–|
|Check in, call, mark no-show|–|–|C|B|D|B|–|–|
|Start and complete consultation status|–|–|–|–|D|–|–|–|
|Track own queue and opt in to waitlist|–|–|–|–|–|–|–|S/V|
|Favorites, review completed visit, complaint|–|–|–|–|–|–|–|S|
|View reviewed public feedback, own stats|A|–|C|B|D|–|–|S|
|Moderate reported review with reason|G|G|–|–|–|–|–|–|
|Patient conversation, history, confirm AI proposal|–|–|–|–|–|–|–|S|
|Redacted handoff or assigned ticket|–|T|C|B|D|B|–|S|
|Approve AI source or enable receptionist|–|–|C|B|–|–|–|–|
|Draft knowledge and corrections|–|–|C|B|D|B|–|–|
|Read invoice or receipt|–|T|C|B|–|B|B|S|
|Collect cash and issue receipt|–|–|C|B|–|B|B|–|
|Initiate hosted payment or request refund|–|–|C|B|–|B|B|S|
|Authorise refund or close variance|–|–|C+|B+|–|–|B+|–|
|Reconcile drawer, post expenses, ledger export|–|–|C|B|–|–|B|–|
|Revenue and performance summaries|A|–|C|B|D|–|B|–|
|Connect or revoke clinic integrations|–|–|C|–|–|–|–|–|
|Monitor redacted settlement exceptions|G|–|C|B|–|–|B|–|
|Read aggregate AI budget and cost|A|A|C|B|–|–|–|–|
|Acknowledge operational alerts|G|G|–|–|–|–|–|–|
|Request controlled audit export|G+|–|C+|–|–|–|–|–|
|Change subscription, branding or paid quota|–|–|C|–|–|–|–|–|
|Global plans, limits, flags and configuration|G+|–|–|–|–|–|–|–|
|Taxonomy, insurance and geographical approval|G|–|–|–|–|–|–|–|
|Health, alerts and aggregate AI usage|G|G|C|B|–|–|–|–|
|Read scoped audit metadata|G|T|C|B|–|–|–|–|
|Approve support access or retention change|G+|–|C+|–|–|–|–|–|
|Execute policy purge or write audit manually|–|–|–|–|–|–|–|–|

Service-only purge executes signed policy after approval and hold checks. A support operator may create and triage platform cases with masked metadata, then request time-bound access. A T grant never grants a raw conversation. A clinician who also owns a practice must select the relevant role for restricted actions. Managers cannot elevate themselves, invite a peer manager, grant owner or widen their branch scope. A doctor can maintain own fees only if the clinic explicitly delegates pricing. A patient may apply as founder or doctor before approval from their personal account. Submission gives no operational grant.

For every permission, test positive role, unrelated actor, wrong branch, expired grant, suspended subject, delegated scope and direct API access with a hidden UI control. For + require different requester and approver, fresh authentication and recorded reason. Approval of verification evidence cannot be performed by the applicant or a member of that practice. Keep historical viewer/support/admin roles mapped only after individual review.
