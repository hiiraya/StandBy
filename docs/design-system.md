# StandBy. responsive design system

StandBy. is a dark-first church-production workspace. The system keeps the
existing **cyan `#00E5FF`**, **rose `#FF3366`**, **amber `#FF9900`**, and
**near-black `#0B0D14`** anchors while making the operational UI legible,
touch-safe, and predictable from a 320px phone to a production desk display.

The implementation source of truth is `app/static/styles/palette.css`; legacy
aliases such as `--primary` remain available for existing components. New work
should use the systematic `--color-*` tokens and the semantic aliases.

## Layout strategy

### Spacing and interaction tokens

| Token | Value | Use |
| --- | ---: | --- |
| `--space-1` | 4px | icon/text optical corrections, dense list gaps |
| `--space-2` | 8px | compact card internals, inline action gaps |
| `--space-3` | 12px | form and card rhythm |
| `--space-4` | 16px | handset page inset, standard panel padding |
| `--space-5` | 24px | tablet page inset and major section gap |
| `--space-6` | 32px | desktop page inset |
| `--space-7` | 48px | large desktop section separation |

Interactive controls have a **44px minimum target**. StandBy uses 46px inputs,
44px primary schedule actions, 52–54px dock targets, and 36px profile/utility
controls only when they are surrounded by a larger touch-safe tap region.

### 320–480px: handset-first workspace

**Priority order**

1. Compact product bar: product name, page context, and profile shortcut.
2. Current service state: greeting, primary action pair, crew/checklist/incident
   signals.
3. The actionable queue or current roster.
4. Contextual detail: readiness, crew list, activity, calendar detail, and
   reporting forms.
5. Persistent five-target dock: Home, Schedule, Checklist, Alerts, and either
   Account for members or More for administrators.

**Reflow and visibility**

- Page insets are 16px at 390–480px and 13–16px at 320px. Cards use 10–14px
  internal padding and 8–12px gaps.
- The desktop header is hidden after JavaScript initializes. The compact bar and
  five dock destinations replace it. Members receive direct **Account** access
  for profile changes, password changes, and confirmed sign-out; administrators
  retain **More** and its role-aware operations drawer. Without JavaScript, the
  regular server-rendered sidebar remains available as a complete navigation
  fallback.
- Dashboard status cards use a two-column rhythm; a third status card spans both
  columns. At 320–360px, crew rows collapse to one column and labels tighten,
  while the 52px dock targets remain intact.
- Tables retain their own horizontal scroll wrapper; the page itself must never
  obtain a horizontal scrollbar.
- Dense calendar cells stay visible; selecting a date changes the planner
  context in place rather than moving the page to a lower editor.
- **Add service slot** is a native, focus-managed bottom sheet. It is full
  width, has a 18px top radius, an internal scroll area, and a sticky 44px
  submit action above the safe-area inset. All service and lighting-role fields
  remain in that sheet.
- Nonessential desktop context (wide roster rail, broad activity feed,
  supplementary statistics) moves below active work instead of being discarded.

**Thumb zone**

The dock is fixed 6–8px above the safe-area bottom edge. The primary action is
placed near the top of the current task or in the sheet’s sticky footer; delete,
publish, and logout confirmations remain explicit rather than becoming
thumb-zone shortcuts.

### 481–767px: large phone and compact landscape

- Keep the compact bar and dock, but allow 18–20px page insets and two-column
  cards where their content has a minimum 150px usable width.
- Schedule forms use two columns only when each field stays at least 180px wide;
  otherwise they retain their single-column sequence.
- A short landscape viewport (up to 960px wide and 560px tall) keeps the
  schedule bottom sheet so its submit control cannot fall below the viewport.
- Calendar grids remain seven columns, but chips abbreviate before any critical
  date, status, or action is hidden.

### 768–1024px: tablet workspace

- **768–960px:** retain the compact product bar and dock. Expand page insets to
  24px, use two columns for dashboard work/detail panels, and display crew in a
  two-column context list.
- **961–1024px landscape:** graduate to the slim desktop header because there is
  enough horizontal room for labelled navigation. The content canvas remains a
  two-column production board rather than a full three-rail desktop.
- Calendar context becomes a 228px rail beside the main calendar/editor when
  room permits; otherwise it precedes the calendar in document order.
- Data grids move from one column to two columns; only wide member/inventory
  tables retain horizontal scrolling.
- The Add service slot panel is a centered floating dialog at normal tablet
  heights. It stays internally scrollable rather than forcing the overall page
to jump.

### 1280px and above: production desk

- Use the full-canvas workspace with the compact 60px horizontal header:
  StandBy brand, role-aware primary destinations, More, alerts, identity, and
  logout. There is one desktop navigation source; contextual panels never
  duplicate it.
- Use 32px page insets, a 1280px content target, 10–14px card gaps, and
  228px calendar context rails where appropriate.
- Command dashboards use the work queue as the dominant column, readiness as
  the adjacent detail column, and recent activity/calendar as contextual panels.
  Crew-on-board fills available vertical space and keeps **View all members**
  at its bottom.
- Schedule slot creation uses a centered 760px dialog with the complete service
  and Light Director / Light Assist / Observer form. The dialog receives initial
  focus, preserves server validation in place, and restores focus to its
  invoker on close.
- Hover enriches controls only as an enhancement: cards lift by 1px, focus and
  hover states use cyan outlines/surfaces, and all affordances remain visible
  without a pointer device.

### Components with fundamentally different breakpoint designs

| Component | Handset | Tablet | Desktop |
| --- | --- | --- | --- |
| Navigation | Compact bar plus five-item thumb dock; members open Account directly, while administrators keep More and its focus-managed drawer. | Dock through 960px; a labelled header starts in landscape when width allows. | Single horizontal header with a compact More disclosure; no permanent navigation rail. |
| Schedule creation | Full-width, internally scrolling bottom sheet with sticky submit action. | Centered dialog when height permits; sheet for short handheld landscape. | 760px centered floating planner with four-up field row and all crew roles visible. |
| Command dashboard | Status cards are two-up; action queue leads; roster/activity follow. | Work and readiness expand to two columns; crew list becomes two-up. | Dominant queue, adjacent readiness, contextual crew/calendar/activity panels use the full canvas. |

### Navigation pattern

Use one role-aware information architecture at every width. Frequent, high-value
destinations are exposed directly. On mobile, members use Home, Schedule,
Checklist, Alerts, and **Account**, intentionally avoiding a repetitive overflow
drawer. Administrators use the same first four targets plus **More**, which keeps
their full role-aware operations drawer, Escape handling, focus trap, and soft
navigation behavior. Account remains the direct member location for profile
changes, password changes, and confirmed sign-out; administrators reach it from
the profile shortcut or their More drawer. The desktop header retains its compact
More disclosure for secondary desktop destinations. Current-route state, logout
confirmation, soft navigation, and the no-JavaScript sidebar fallback remain
consistent across the shell.

## Color system

### Primary cyan — `color-primary-*`

| Token | Hex | Token | Hex |
| --- | --- | --- | --- |
| `--color-primary-50` | `#E6FCFF` | `--color-primary-500` | `#00E5FF` |
| `--color-primary-100` | `#B8F7FF` | `--color-primary-600` | `#00B8CC` |
| `--color-primary-200` | `#7AEEFF` | `--color-primary-700` | `#008A99` |
| `--color-primary-300` | `#3AE7FF` | `--color-primary-800` | `#005C66` |
| `--color-primary-400` | `#12E5FF` | `--color-primary-900` | `#003640` |

### Secondary rose — `color-secondary-*`

| Token | Hex | Token | Hex |
| --- | --- | --- | --- |
| `--color-secondary-50` | `#FFF0F4` | `--color-secondary-500` | `#FF3366` |
| `--color-secondary-100` | `#FFE0E9` | `--color-secondary-600` | `#D62956` |
| `--color-secondary-200` | `#FFC2D2` | `--color-secondary-700` | `#A81F44` |
| `--color-secondary-300` | `#FF99B3` | `--color-secondary-800` | `#7A1632` |
| `--color-secondary-400` | `#FF668A` | `--color-secondary-900` | `#4D0E20` |

Rose is a warm, near-complementary counterpoint to cyan. It is intentionally
reserved for incidents, destructive paths, and alerts so the operational
hierarchy remains calm until something needs attention.

### Neutral scale — `color-neutral-*`

| Token | Hex | Token | Hex |
| --- | --- | --- | --- |
| `--color-neutral-50` | `#F7F8FC` | `--color-neutral-500` | `#697386` |
| `--color-neutral-100` | `#E9ECF5` | `--color-neutral-600` | `#4B5568` |
| `--color-neutral-200` | `#CBD2DF` | `--color-neutral-700` | `#303849` |
| `--color-neutral-300` | `#B7BECE` | `--color-neutral-800` | `#1C2230` |
| `--color-neutral-400` | `#98A2B4` | `--color-neutral-900` | `#0B0D14` |

### Semantic colors

| Intent | Light | Default | Dark | Guidance |
| --- | --- | --- | --- | --- |
| Success | `--color-success-light` `#B8F5CC` | `--color-success-default` `#4ADE80` | `--color-success-dark` `#15803D` | confirmed, ready, complete |
| Warning | `--color-warning-light` `#FFD699` | `--color-warning-default` `#FF9900` | `--color-warning-dark` `#A36200` | pending, needs review, draft |
| Error | `--color-error-light` `#FF99B3` | `--color-error-default` `#FF3366` | `--color-error-dark` `#A81F44` | incidents, failures, irreversible actions |
| Info | `--color-info-light` `#B9ECFF` | `--color-info-default` `#60A5FA` | `--color-info-dark` `#1D4ED8` | neutral notices and guidance |

Amber is analogous to rose and gives the system a clear attention ladder:
cyan means active/ready, amber means review, and rose means urgent. The cool
near-black neutral field and technical cyan keep the result startup-clean and
luxury-controlled rather than theatrical, while the warm accents retain a
friendly church-production warmth.

## WCAG contrast contract

Ratios use WCAG 2 relative luminance, rounded to two decimal places. **AAA**
means at least 7:1 for normal text. Only the following pairs are approved for
text or text-bearing controls; the rose 500 failure is retained in the table to
make the restriction explicit.

| Foreground | Background | Ratio | AAA normal text |
| --- | --- | ---: | --- |
| Neutral 50 `#F7F8FC` | Neutral 900 `#0B0D14` | 18.29:1 | Pass |
| Neutral 200 `#CBD2DF` | Neutral 900 `#0B0D14` | 12.78:1 | Pass |
| Neutral 300 `#B7BECE` | Neutral 800 `#1C2230` | 8.53:1 | Pass |
| Neutral 400 `#98A2B4` | Neutral 800 `#1C2230` | 6.18:1 | **Fail** — decoration only |
| Primary 500 `#00E5FF` | Neutral 800 `#1C2230` | 10.34:1 | Pass |
| Secondary 300 / Error light `#FF99B3` | Neutral 800 `#1C2230` | 7.92:1 | Pass |
| Secondary 500 / Error default `#FF3366` | Neutral 900 `#0B0D14` | 5.47:1 | **Fail** — border, icon, glow, or large non-text signal only |
| Warning default `#FF9900` | Neutral 800 `#1C2230` | 7.43:1 | Pass |
| Success default `#4ADE80` | Neutral 800 `#1C2230` | 9.12:1 | Pass |
| Info light `#B9ECFF` | Neutral 800 `#1C2230` | 12.50:1 | Pass |
| Neutral 900 `#0B0D14` | Primary 500 `#00E5FF` fill | 12.62:1 | Pass |
| Neutral 900 `#0B0D14` | Error light `#FF99B3` fill | 9.67:1 | Pass |
| Neutral 900 `#0B0D14` | Warning default `#FF9900` fill | 9.07:1 | Pass |
| Neutral 900 `#0B0D14` | Success default `#4ADE80` fill | 11.14:1 | Pass |
| Neutral 900 `#0B0D14` | Info default `#60A5FA` fill | 7.63:1 | Pass |
| Neutral 50 `#F7F8FC` | Primary 800 `#005C66` fill | 7.27:1 | Pass |
| Neutral 50 `#F7F8FC` | Secondary 800 `#7A1632` fill | 9.95:1 | Pass |
| Neutral 50 `#F7F8FC` | Error default `#FF3366` fill | 3.34:1 | **Fail** — never use this pairing |

### Dark mode mapping

The primitive scales do not change between modes; changing source hue would
break status recognition. The dark variant changes **roles**, not brand identity:

| Role | Light-mode reference | StandBy dark-mode token |
| --- | --- | --- |
| Canvas | Neutral 50 | `--color-surface-canvas` → Neutral 900 |
| Raised/control surface | Neutral 100 / 200 | `--color-surface-raised` → Neutral 800 |
| Primary content | Neutral 900 | `--color-content-primary` → Neutral 50 |
| Supporting content | Neutral 700 | `--color-content-secondary` → Neutral 200 |
| Small but readable content | Neutral 600 | `--color-content-muted` → Neutral 300 |
| Primary action | Primary 800 with Neutral 50 text | Primary 500 with Neutral 900 text |
| Danger text/action | Secondary 800 fill with Neutral 50 text | Error light text or Error light fill with Neutral 900 text |
| Status text on dark surfaces | semantic default where it passes | `--color-*-text` (light semantic token where needed) |

This mapping is dark-first by design. It avoids low-contrast gray-on-black,
white-on-rose, and dark-blue-on-black failures while preserving StandBy’s
established cyan, rose, amber, and neutral identity.
