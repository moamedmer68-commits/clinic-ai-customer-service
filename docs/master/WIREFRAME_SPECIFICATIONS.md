# Annotated low-fidelity layouts

Use [screen IDs](SCREEN_INVENTORY.md) and [design tokens](DESIGN_SYSTEM.md). Read the following as spatial diagrams. Vertical lines split columns, horizontal rows follow reading order. Numbered regions are annotations, not visible labels. The patient default is a 390px phone and the staff default a 1366px laptop. RTL mirrors columns, preserving semantic sequence. All records below are illustrative placeholders.

## W01 · Homepage G01

~~~text
[1 Mark                 Language   Sign in]
[2 Find a visit near you                  ]
[  Doctor name, specialty or clinic      v]
[  Governorate   v ][ Area               v]
[3              Search                   ]
[4 Browse specialties   /   Find a clinic ]
[5 How verification works   Help          ]
~~~

1. Keep header compact. Guests can start search immediately.
2. One visible search label, suggestions grouped by entity, no automatic location request.
3. Submit on Enter or button. Open results with submitted choices visible.
4. Offer browsing when the user lacks a provider name.
5. Describe verification scope. Wide layouts put fields in one line and directory lists below.

## W02 · Search results G02

~~~text
[1 Back     Specialty · Area       Change ]
[2 Filters (2)   Sort: earliest    List/Map]
[  Today ×       Under price ×            ]
[3 Photo  Doctor name · Verified          ]
[         Specialty · Rating (count)      ]
[         Branch · Area · Visit fee       ]
[4        Next time    [Choose]   Compare ]
[-----------------------------------------]
[5 More doctors                    Next   ]
~~~

1. Keep search editable. Back from a profile returns to the same row.
2. Filter sheet includes date, maximum fee, coverage, gender preference and review threshold. Desktop uses a persistent facet column. Show Map only where supported.
3. Name link opens profile. Hide ratings with no verified data in favor of neutral text.
4. Bind every time to a branch and service. If unavailable, offer next date, never a fabricated time.
5. Cursor loading preserves position. Zero results offer one specific filter to relax.

## W03 · Doctor profile G05

~~~text
[1 Portrait   Doctor · Verified           ]
[  Specialty / Qualifications / Reviews   ]
[2 Clinic and branch                    v ]
[3 Consultation type    Duration      Fee ]
[4 Today   Tomorrow   Choose date         ]
[  Time A       Time B       Time C       ]
[5 Policies · Directions · Full profile   ]
[  Selected day and fee       [Continue]  ]
~~~

1. Verification opens a scoped explanation. Save and Compare stay secondary.
2. Show branch address directly below selected clinic.
3. Recalculate displayed price and duration on type change.
4. Time group has explicit zone and accessible day names. Desktop pins regions 2–4 beside profile.
5. Reserve bottom space for the action and expose cancellation policy before commitment.

## W04 · Clinic profile G07

~~~text
[1 Clinic name   Approved   Contact       ]
[2 Branch selector · Area                 ]
[  Address / Hours / Access / Directions  ]
[3 Services · Accepted coverage · Policy  ]
[4 Doctors at this branch                 ]
[  Doctor row     Fee       [View times]  ]
~~~

1. Use only approved contact details. No private staff identifiers.
2. Directions link works with text address if map is blocked.
3. Distinguish listed coverage from confirmed eligibility.
4. Changing branch atomically replaces roster, pricing and policies. Desktop places branch summary beside roster.

## W05 · Appointment booking B01–B02

~~~text
[1 Back   Doctor · Clinic · Branch        ]
[2 Visit type    Length    Price          ]
[  Date list   | accessible calendar      ]
[  Morning slots / Afternoon slots        ]
[3 Book for: Self                 Change  ]
[4 Absolute time · Address · Total        ]
[  Payment method and cancellation terms  ]
[5 [Confirm appointment]        Edit time ]
~~~

1. Keep identity visible through login. Returning from a selected slot opens review directly after revalidation.
2. Show selection controls when editing. A held slot shows server expiry, a selection without a hold has no countdown.
3. Hide Change without active delegation. Never default to the last dependent.
4. Summarize confirmed fees in EGP, change of terms requires a fresh review.
5. One explicit action. Show “Checking status” on timeout. Wide layout places review beside selection and keeps price visible.

## W06 · Confirmation B03

~~~text
[1 Confirmed               Reference      ]
[2 Subject · Full date and local time     ]
[  Doctor / Service / Branch / Address    ]
[  Amount due at clinic                   ]
[3 [Manage appointment]       Directions  ]
[4 Delivery status     Get help           ]
~~~

1. Focus heading on transition. Render committed reference only.
2. Provide printable summary with clinic zone and visible payment state.
3. Manage opens permitted changes. Back cannot resubmit.
4. A delivery failure leaves the confirmation visible. Wide layout uses an adjacent directions pane.

## W07 · Patient home P01

~~~text
[1 Mark          Notices       Account    ]
[2 Your next visit              Status    ]
[  Date · Doctor · Branch        [Manage] ]
[3 Upcoming / Previous             All    ]
[4 Search       Visits      Help       Me ]
~~~

1. Account menu contains security, privacy, language and logout.
2. No future visits shows a Find a doctor action, never an empty dashboard grid.
3. Show clinic and subject per row. Previous visits link to receipt and eligible review.
4. Wide layout uses a header instead of bottom bar, with upcoming and past regions side by side.

## W08 · Assistant P09

~~~text
[1 History   Clinic · Branch        Exit  ]
[  Administrative help only   Book directly]
[2 Patient turn                           ]
[  Assistant turn            Source       ]
[3 Proposal: visit, fee, date and location]
[  [Review]  Change  Dismiss              ]
[4 Ask reception     Message       Send   ]
~~~

1. Clinic switch warns about pending work. Start a separate context.
2. Preserve reading position. Label language changes and source titles.
3. Structured proposal leads to the same review as manual actions. Dismiss clears the proposal only.
4. Keep support and direct booking available during provider failure. Desktop shows history and review in separate panes.

## W09 · Doctor dashboard D01

~~~text
[1 Clinic / Branch       Today         Lock]
[2 Agenda | Next: time · subject   [Open] ]
[         | Time   Status    Visit   Action]
[3 Hours  | Time   Busy                    ]
[  Team*  | Time   Checked in     [Start]  ]
[4 Alerts | [Block time]     View calendar ]
~~~

1. Date and membership are explicit.
2. Announce only the changed row. Open visits in a detail pane.
3. Busy intervals omit another clinic's details. Asterisk means separate management grant.
4. Keep closure accessible with impact review. Narrow mode collapses rail above a day list.

## W10 · Appointment calendar D03

~~~text
[1 Branch   Doctor v   < Date >   Day/Week]
[2 Time | Lane A       | Lane B   | Detail]
[  09   | Confirmed    | Blocked  | Status]
[  10   | Open         | Busy     | Review]
[3      | Exceptions              | Move  ]
[4 [New visit]   Hours   Agenda alternative]
~~~

1. Scope changes clear selection and refresh time zone.
2. Each lane has a named header, text status and visible current-time line.
3. Move opens old/new comparison. No drag required. Keep original on conflict.
4. Phone defaults to linear agenda with date controls. Return focus to updated record.

## W11 · Reception R01

~~~text
[1 Branch    Date    Search   [+ Visit] Lock]
[2 Arrivals  Waiting  Handoffs  Last update ]
[3 Time  Patient  Doctor  Status   | Detail ]
[  Row selected                    | Verify ]
[  Row                             | Check in]
[4 Keyboard help     Phone / Walk-in        ]
~~~

1. Branch remains visible during search and fast entry.
2. Separate waiting-room count from support cases and indicate stale data.
3. Mask contact until authorized reveal. Verify two agreed identifiers before arrival. Keep focus on selected row after response.
4. Narrow mode moves detail into a dedicated screen. Alternate actions use named buttons.

## W12 · Live queue R04 and P08

~~~text
[1 Branch / Doctor   Updated at   Refresh  ]
[2 Waiting      | Called      | In service ]
[  Ticket       | Ticket      | Ticket     ]
[3 [Call next]    Delay notice    Pause view]
[4 Private patient view                    ]
[  Your ticket / Ahead / Estimate / Updated]
~~~

1. Reconnect by fetching a fresh snapshot before allowing queue actions.
2. Each column has a count and ordered list. On mobile use selectable states with counts.
3. Disable duplicate calls. Delay notification includes reason category and audience preview.
4. Separate authorized route, never an embedded patient preview of staff data. If confidence is low, omit estimate.

## W13 · Clinic onboarding C01

~~~text
[1 Clinic application          Save & exit ]
[2 Details     | Legal name and contact    ]
[  Branch      | Area, address, hours      ]
[  Evidence    | Credential upload status  ]
[3 Review      | Missing items / preview   ]
[4             | Back       [Submit review]|
~~~

1. Resume only an authorized draft.
2. Narrow mode uses step title and progress text. Validate each stage before progression.
3. Link each issue to a field. Display evidence checks independently from publication.
4. Show submission ID and correction status. Only independent approval permits publication.

## W14 · Platform overview A01

~~~text
[1 Platform   Reporting period   Freshness ]
[2 Incidents | Active issue    [Investigate]]
[3 Reviews   | Approval queue  Age   Owner ]
[  Tenants   | Clinic / Doctor     [Review]]
[4 Usage     | Bookings trend   AI budget  ]
[  Audit     | Restricted links by grant   ]
~~~

1. Keep platform context distinct from clinic work.
2. Elevate booking failures before AI degradation.
3. Open credential evidence only after a permitted selection, preserving queue filters.
4. Show aggregate trends with table equivalents. At narrow widths stack incidents and approvals first. No patient identifiers on the overview.
