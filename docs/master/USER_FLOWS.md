# Journey and recovery flows

Nodes refer to the [screen inventory](SCREEN_INVENTORY.md). A path represents an authorized interaction. Recheck subject, actor, scope, resource version and state at every commitment. Typed conflicts lead to review, never silent substitution.

## Discovery through attendance

```mermaid
flowchart TD
  Home[G01 Home] --> Directory[G03 Specialty or area]
  Home --> Search[G02 Search and filter]
  Directory --> Search
  Search <--> Map[G04 Optional map or list]
  Search <--> Compare[G06 Compare]
  Search --> Clinic[G07 Clinic and branch]
  Compare --> Profile[G05 Doctor]
  Clinic --> Profile
  Search --> Profile
  Profile --> Slot[B01 Service and time]
  Slot -->|none| Wait[P07 Waitlist]
  Wait -->|valid offer| Slot
  Slot --> Session{Authenticated?}
  Session -->|no| Login[I01 or I02]
  Login --> Verify[I04 Verify if required]
  Verify --> Check{Still available?}
  Session -->|yes| Check
  Check -->|no| Slot
  Check -->|yes| Review[B02 Review visit]
  Family[P04 Approved delegation] --> Review
  Review -->|change| Slot
  Review -->|explicit confirmation| Result{Server result}
  Result -->|conflict or expiry| Slot
  Result -->|unknown| Status[Retrieve status with same operation key]
  Status --> Result
  Result -->|confirmed| Receipt[B03 Receipt]
  Receipt --> Visit[B04 Visit]
  Visit --> Turn[P08 Own queue token]
```

Allow users to select a concrete time from results or profile and skip any already answered selection. If status is unknown after bounded lookup, retain the reference, offer support and prevent a second write until reconciled.

## Patient self-service and financial recovery

```mermaid
flowchart LR
  Dash[P01 Dashboard] --> Visits[P02 Upcoming and past]
  Visits --> Visit[B04 Visit]
  Visit --> Move[B05 Compare new time]
  Move -->|atomic success| New[B03 New receipt]
  Move -->|failed| Visit
  Visit --> Cancel[B06 Review cancellation]
  Cancel -->|keep original or confirmed change| Visit
  Visit --> Checkout[P15 Hosted payment]
  Checkout --> Verified{Server confirms settlement?}
  Verified -->|yes| Money[P14 Receipt history]
  Verified -->|pending or failed| Balance[Recheck status before retry]
  Balance --> Visit
  Visit -->|completed| Review[P06 Verified review]
  Dash --> Personal[P03 Profile and preferences]
  Personal --> Privacy[P12 Rights request]
  Privacy --> Auth[I04 Step up]
  Auth --> Intake[Request status and protected delivery]
  Personal --> Security[I05 Devices and MFA]
  Recover[I03 Password reset] --> Login[I01 Fresh sign-in]
  Dash --> Saved[P05 Favorites]
  Saved --> Profile[G05 Doctor]
  Dash --> Notice[P11 Notifications]
  Notice --> Visit
  Dash --> Help[P13 Support]
```

## Assisted booking and handoff

```mermaid
flowchart TD
  History[P10 Scoped history] --> Chat[P09 Select clinic]
  Chat --> Classify{Administrative request}
  Classify -->|change clinic| Reset[Cancel pending proposal and clear private view]
  Reset --> Chat
  Classify -->|ambiguous| Clarify[Choose doctor, time or branch]
  Clarify --> Chat
  Classify -->|FAQ| Source[Approved source or abstention]
  Classify -->|action| Offer[Show validated real terms]
  Offer -->|dismiss| Chat
  Offer -->|choose action| Review[B02 or B05 or B06]
  Review -->|expired| Chat
  Review -->|committed| Record[B03 or B04]
  Classify -->|provider down| Manual[G02 or B04]
  Classify -->|needs person| Ask[Explain scope and request consent]
  Ask -->|decline| Manual
  Ask -->|accept| Ticket[P13 Case reference]
  Ticket --> Desk[R05 Authorized reception]
  Desk -->|acknowledge and resolve| Update[Patient-facing status]
```

No clinical recommendation. Use reviewed boundary copy and contact paths for out-of-scope requests. Direct support remains available even without an active chat.

## Clinic activation, scheduling and optional services

```mermaid
flowchart TD
  Founder[C01 Application] --> Status[C02 Review status]
  Status --> Admin[A02 Independent clinic approval]
  Admin -->|changes| Founder
  Admin -->|approved| Branch[C03 Branches]
  Branch --> Team[C05 Invite, accept and assign]
  Team --> Doctor[D02 Professional profile]
  Doctor --> Verify[A03 Doctor verification]
  Verify -->|correction| Doctor
  Verify -->|approved| Terms[C04 Type, duration and price]
  Terms --> Hours[D04 Hours and exceptions]
  Hours --> Conflict{Global availability check}
  Conflict -->|blocked| Hours
  Conflict -->|clear| Preview[C06 Preview and share]
  Preview --> Public[G07 Public listing]
  Branch --> Knowledge[C08 Approved sources]
  Knowledge --> Config[C07 Test and enable AI]
  Branch --> Subscription[C09 Plan and renewal]
  Branch --> Extensions[C10 Review integration permissions]
  Extensions -->|approve| Connected[Check sync and offer disconnect]
  Subscription -->|change| Impact[Review quota impact and effective date]
```

Verify individual membership and evidence independently of clinic approval. Public release needs a valid assignment and approved content. Configuring AI or paid integrations is optional.

## A shift at the clinic

```mermaid
flowchart TD
  Scope[I06 Choose branch] --> Desk[R01 Today]
  Desk --> Lookup[D06 Patient match]
  Lookup --> Phone[R02 Telephone or walk-in]
  Phone -->|review and commit| Visit[R03 Visit operations]
  Desk --> Visit
  Visit -->|arrival| Room[R04 Waiting room]
  Room -->|call next| Doctor[D01 Doctor agenda]
  Doctor -->|start then complete| Visit
  Visit -->|no-show or cancellation| End[Update history and release eligible capacity]
  Visit -->|charge due| Cash[F01 Collect]
  Cash --> Print[F02 Receipt]
  Print --> Close[F03 Reconcile]
  Close -->|variance| Approval[Independent review and adjustment]
  Doctor --> Calendar[D03 Calendar]
  Calendar --> Emergency[D05 Emergency closure]
  Emergency --> Block[Block new bookings and review affected visits]
  Block --> Inbox[R07 Contact and recovery list]
  Inbox --> Visit
  Desk --> Activity[R06 Activity]
  Doctor --> Performance[D07 Performance]
  Doctor --> Reviews[D08 Reviews]
```

## Platform controls

```mermaid
flowchart LR
  Overview[A01 Platform overview] --> Incident[A11 Alert and runbook]
  Incident --> Flags[A10 Scope change and approval]
  Overview --> Clinics[A02 Clinic decisions]
  Overview --> Doctors[A03 Credential decisions]
  Overview --> Users[A04 Account controls]
  Overview --> Analytics[A08 Aggregate analytics]
  Analytics --> Usage[A09 AI costs]
  Usage --> Limits[A05 Plans and limits]
  Limits --> Pay[A06 Payment exceptions]
  Overview --> Lists[A07 Directory]
  Overview --> Privacy[A13 Privacy and retention]
  Support[S01 Assigned complaint] --> Mod[A14 Moderation]
  Support --> Grant[Time-bound approved access if required]
  Grant --> Audit[A12 Scoped audit]
  Mod --> Audit
  Flags --> Audit
  Privacy --> Audit
  Users --> Audit
```

All sensitive reads and changes generate audit evidence, including paths omitted from the last diagram for readability. End temporary access on resolution or expiry. Separate masked platform support cases from branch handoffs.
