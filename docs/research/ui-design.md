# Newton UI design system

Tokens: `docs/design/tokens.css`. Mascot: `docs/design/mascot/*.svg`. Window assumed 1200x760 (min 960x600).

## 1. Direction: a study notebook, not a dashboard
- Warm paper / warm graphite, one ink-teal accent. Marigold belongs to the mascot and streaks only.
- Serif for page titles and the greeting; sans everywhere else; tabular figures for time.
- Separate with space and hairlines. Cards only for something actionable. Shadows only on overlays.
- No gradients, no blur/glass, no emoji, no row of KPI tiles, no streak-loss guilt.
- Keyboard first; every shortcut is printed next to its action.

## 2. References and what we take
| Source | Take | Confidence |
|---|---|---|
| [Linear refresh, Mar 2026](https://linear.app/now/behind-the-latest-design-refresh) | Dimmer sidebar, warmer gray, fewer/softer dividers, fewer icons | first party |
| [Raycast manual](https://manual.raycast.com/keyboard-shortcuts), [blog](https://raycast.com/blog/a-fresh-look-and-feel) | Ctrl+K action list, contextual shortcuts shown, Esc backs out | first party |
| [Arc review](https://tidbits.com/2023/05/01/arc-will-change-the-way-you-work-on-the-web/) | Collapsible sidebar as the home of context; one command bar | secondary |
| [Notion study](https://blakecrosley.com/guides/design/notion) | Quiet type, readable column, slash commands | secondary |
| [KDE HIG accessibility](https://develop.kde.org/hig/accessibility/) | Keyboard-only test, focus differs from selection, animations off = instant, test large fonts | first party |
| [WCAG 2.2](https://w3.org/WAI/standards-guidelines/wcag/new-in-22/) | 4.5:1 text, 3:1 UI, 24px targets; [motion can be disabled](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html) (AAA) | first party |

## 3. Tokens and theming
Rules: hover = `--color-hover`; selected = `--color-selected` plus a 2px accent bar; focus = 2px `--color-focus` outline.
Subject colours are marks only and always carry P/C/M. `--color-border` is decorative; inputs and checkboxes use `-strong`.

Worst-case contrast for each token over every background it is meant for (computed from `tokens.css`, WCAG formula):

| Foreground (minimum) | Light | Dark |
|---|---|---|
| text / text-2 / text-3 (4.5) | 13.0 / 6.9 / 4.9 | 10.2 / 6.5 / 4.7 |
| accent-text (4.5) / on-accent on accent (4.5) | 5.4 / 5.5 | 6.6 / 7.8 |
| success / warning / danger text (4.5) | 5.7 / 6.0 / 5.5 | 7.1 / 7.3 / 6.4 |
| border-strong / focus / accent (3.0) | 3.5 / 4.2 / 5.1 | 3.5 / 7.5 / 7.5 |
| lowest subject mark (3.0) | 3.9 | 4.5 |

The subject trio also passes the dataviz palette validator (all pairs, protan/deutan) in both themes.

- **Theme/motion:** do not rely on QtWebEngine forwarding OS settings (unverified). The host sets `data-theme` from
  `QGuiApplication.styleHints().colorScheme()`, and `data-motion="reduced"` when kdeglobals `[KDE] AnimationDurationFactor=0`.
  QML gets a `Theme` singleton with the same values. `light-dark()` needs Chromium 123+; this machine has 140.
- **KDE fit:** native KWin decorations (no custom titlebar), system colour scheme, UI scale via root font size.
  Keep our accent by default: an arbitrary KDE accent is not contrast-checked.
- **Fonts (bundle, no CDN):** Inter, Source Serif 4, JetBrains Mono, all OFL-1.1. Fallbacks installed here: Adwaita Sans,
  Noto Serif, Adwaita Mono, Noto Sans Devanagari. Ship files unmodified (Source Serif reserves the name "Source").
  Math: KaTeX (MIT), bundled locally; check its font licence before redistribution.
- **HD 5500:** no `backdrop-filter`, no animated shadows/filters; animate only `transform` and `opacity`.

## 4. Layouts
### 4.1 Shell
```
+------------------+-----------------------------------------------------+
| Newton      [<] | Page title                        [Search  Ctrl+K]  |
|   Home      ^1   |-----------------------------------------------------|
|   Chat      ^2   |                                                     |
|   Tasks     ^3   |                   page content                      |
|   Focus     ^4   |                                                     |
|   Notes     ^5   |                                                     |
| Subjects         |                                                     |
|   P  C  M        |                                                     |
| [24:18  pause]   |                                                     |
|   Settings  ^,   |                                                     |
+------------------+-----------------------------------------------------+
```
Sidebar 220px, rail 56px (Ctrl+B, automatic below 1000px; tooltips in rail). A subject click filters the current page.
The mini timer appears only while running. Ctrl+K searches pages, chats, notes, tasks and actions.

### 4.2 Home: one "today" sheet
```
  Wed 30 Dec  |  JEE Main in N days
  Good evening. Pick up where you left off.
  +-------------------------------------------------------------------+
  | NEXT UP  Rotation: 12 PYQs left  (P)           [Start 50 min  Ent]|
  +-------------------------------------------------------------------+
  Today                                  This week
   o 17:00  Rotation PYQs       50m P     P  ========--   6h10
   o 18:15  Mole concept        25m C     C  =====-----   3h40
   o 19:00  Definite integrals  50m M     M  ==========   7h05
   + Add                                 Revise today (3)
                                          Thermodynamics, 7 days ago
```
One primary action. Right column drops below "Today" under 960px. Bars have value labels and a table tooltip.
Exam date is user-set. Empty state: idle Newton and "What are we studying today?" with a quick-add field.

### 4.3 Chat workspace
```
| side | Chats       [+] | Rotational motion        [P Physics v] [...]  |
|      | [search]        |-----------------------------------------------|
|      | Today           |            You   [screenshot]  Why does ...?  |
|      |  Rolling, why.. |  Newton   Look at the contact point first.     |
|      |  Buffer pH      |          v = wR                               |
|      | Yesterday       |  [Next hint] [Full solution] [Save to notes]  |
|      |                 |-----------------------------------------------|
|      |                 | | Ask anything...                           | |
|      |                 | | [attach][screen][mic]  Hint|Explain|Solve | |
```
- Answers are unboxed text in a 720px column; only the student's turns get a tinted block.
- Hint mode (default for problems): hint 1, hint 2, then solution. Alt+M cycles modes.
- Enter sends, Shift+Enter breaks, Esc stops. Autoscroll only when already at the bottom.
- Batch streamed text to ~10 updates/s; typeset math when a block closes, not per token.
- Errors stay inline with Retry and keep the draft. Footer note on solutions: "Check important results."

### 4.4 Tasks
```
| Tasks                          [Today] [Upcoming] [Backlog] [Done]     |
| [ + integration pyq #maths tomorrow 45m                             ]  |
| Carried over (1)                                                       |
|  [ ] Redox balancing sheet                C   yesterday   30m          |
| Today (3)                                                              |
|  [ ] Rotation PYQs 2019-2024              P   17:00       50m   [>]    |
|  [x] NCERT 6.3 exercises                  M   done        25m          |
```
Quick-add parses `#subject`, date, duration and shows the parsed chips before Enter. "Carried over", never a red "Overdue".
Done/delete show an Undo toast. Detail opens as a right drawer (E). Drag to reorder has Alt+Up/Down equivalents.

### 4.5 Focus timer
```
|                     Rotation PYQs  (P Physics)                         |
|                              24:18                                     |
|                    =============-------                                |
|                    Session 2 of 4   # # . .                            |
|            [Pause  Space]   [Skip  S]   [End]                          |
|        25/5    50/10    Custom    Mock paper 3h                        |
|  Parking lot (P): [ jot the distraction, handle it later           ]   |
```
Z hides the sidebar. Redraw once per second; time comes from a stored end timestamp, so it survives sleep and window close.
Mascot sleeps and nothing else notifies. Mock mode has no pause prompt or chat. On finish: log minutes, ask "How did it go?"

### 4.6 Notes
```
| side | Notebooks     | Rotation            | Rolling without slipping   |
|      | v Physics     | > Rolling without.. |              [Edit|Preview]|
|      |    Mechanics  |   Torque basics     | The contact point is at    |
|      | > Chemistry   |   Moment of inertia | rest, so v = wR.           |
|      | > Maths       | [+ New  Ctrl+N]     | K = (1/2)mv^2 (1 + k^2/R^2)|
|      |               |                     | Type / for blocks          |
```
Markdown + KaTeX, autosave with "Saved" text. Slash menu: heading, formula, image, flashcard, ask Newton about selection.
Below 1100px the notebook tree collapses into a breadcrumb menu.

### 4.7 Settings
```
| Appearance  | Theme        (o) System  ( ) Light  ( ) Dark             |
| Study       | Motion       (o) System  ( ) Reduced  ( ) Full           |
| Mascot      | Text size    [-] 100% [+]       Contrast [Standard v]    |
| AI provider | Show Newton on desktop [on]      Size [S|M|L]  Quiet [off]|
| Privacy     | Start at login [off]                                     |
| Shortcuts   |                                                          |
| Data, About |                                                          |
```
Changes apply immediately. API key is masked and stored via KWallet/libsecret. Privacy lists what leaves the machine.
Data: export and delete everything. About: third-party licences. Mascot S/M/L = 72/96/128px (`mascot.size`).

### 4.8 Quick panel (QML, 400x520)
```
+--------------------------------------+
| [Newton]  Listening...      [pin] [x] |
|--------------------------------------|
|  last answer, scrolls                |
|  [Copy]  [Open in app  Ctrl+Enter]   |
|--------------------------------------|
| [ Ask...                           ] |
| [screen] [mic]    Hint|Explain|Solve |
|--------------------------------------|
| 24:18 [pause]               [+ Task] |
+--------------------------------------+
```
Opens beside the mascot with focus in the input. Esc closes; outside click closes unless pinned.
Screen: hide panel, portal region capture, return with a removable thumbnail; nothing is sent until Enter.
State is always written as text too. Wayland placement likely needs layer-shell (confirm from PySide6).

## 5. Keyboard
| Scope | Keys |
|---|---|
| Global (portal, rebindable) | Meta+Shift+Space quick panel; Meta+Shift+G ask about a screen region |
| App | Ctrl+K palette; Ctrl+1..5 pages; Ctrl+, settings; Ctrl+B sidebar; Ctrl+N new item; Ctrl+L input; ? help |
| App | Ctrl+Shift+F timer start/pause; Esc closes the top layer |
| Task list | J/K or arrows; Space done; E edit; D date; F focus; Del delete; 1/2/3 subject |
| Focus | Space pause; S skip; P parking lot; Z zen |
| Notes | Ctrl+E edit/preview; Ctrl+F find |

Single-letter keys act only while that list or view has focus, never in text fields. Neither global default appears in
this machine's `kglobalshortcutsrc` (Meta+G and Meta+Shift+A are taken).

## 6. Mascot: Newton
The mascot, Newton, is a sitting page-pebble with one dog-eared corner
that works as an ear, two capsule eyes, and a marigold "point" floating beside it that signals attention.

**Personality:** curious, calm, a little dry. Praises finished work and recovery, not raw hours. Admits uncertainty
("I'm not sure, check this in NCERT"). Never guilt-trips, never interrupts focus. Copy: "Good catch." /
"Stuck is fine. Which step?" / "That set is done. Take five."

Parts (same ids in every file): `shadow`, `character` (`body`, `fold`, `face` > `eye-left`, `eye-right`, `mouth`),
`point`, `fx`. Body `#1f8a7e` is 3.9:1 on light bg and 4.2:1 on dark; eyes on body 4.0:1. One palette for both themes.

| State | Trigger | Motion (units are viewBox px) | Run |
|---|---|---|---|
| idle | default | blink: eyes scaleY 1 > .1 > 1, 140ms, every 4-7s | otherwise still |
| hover | pointer over | ear 0 > -12deg 160ms OutBack; point up 6; eyes follow max 2 | once |
| listening | mic open | point scale 1 + 0.35*mic level; arcs opacity .25 <> 1, 900ms | while open |
| thinking | waiting | point + trail sway -20 <> +20deg about (64,64), 1200ms InOutSine | while waiting |
| responding | tokens arrive | mouth scaleY .35 <> 1 every 140ms; side lines fade | stop on pause |
| sleeping | 5 min idle, or focus | squash; point rests on ground; z opacity swaps every 2s | no tweens |
| celebrating | task/session done | hop 14 up twice (420ms each); ear flick; confetti out + fade 900ms | once, then idle |

**Cheap implementation:** build `Mascot.qml` from the same geometry: `Rectangle` for eyes and point, static `Shape`
(`CurveRenderer`) or cached `Image` for body and ear. Animate with `ScaleAnimator`, `RotationAnimator`,
`OpacityAnimator`, `YAnimator`. Never animate path data (CPU retessellation per
[Qt docs](https://doc.qt.io/qt-6/qml-qtquick-shapes-shape.html)). No `MultiEffect` or blur. Stop all timers when hidden
or locked. Reduced motion: swap stills, no loops; celebrating shows for 1.5s. Measure CPU on target; aim under 1% idle.
In HTML use `<img>` for stills (repeated inline SVGs would duplicate ids).

All seven SVGs were rendered with Qt 6.12.1 (software backend) and are legible at 48px. Animation is not yet built
or profiled.

## 7. Icons: Lucide
ISC, with MIT (Cole Bemis) for the Feather-derived subset: both permit redistribution if the notices ship
([LICENSE](https://github.com/lucide-icons/lucide/blob/main/LICENSE)). Vendor only the SVGs used from
`lucide-static` 1.97.0 (names below checked against it) and put the whole LICENSE in third-party notices.
16/20px, stroke 1.75, `currentColor`; in QML tint through `icon.color`. Icon-only buttons need a name and tooltip.

`house` `message-circle` `list-checks` `timer` `notebook-pen` `settings` `search` `plus` `arrow-up` (send)
`circle-stop` `mic` `paperclip` `scan` (screen) `play` `pause` `skip-forward` `rotate-ccw` `check` `x` `pencil-line`
`trash-2` `copy` `calendar` `flame` `lightbulb` (hint) `panel-left` `ellipsis` `triangle-alert`

## 8. Open items
- Align with `newton/core/settings.py` (in progress): `theme` needs system/light/dark (default is `dark`), and
  `chat.default_mode` is `teacher` while this design has Hint/Explain/Solve. Agree one set of mode names.
- `tokens.css` contrast is computed, but the file has not been loaded in QtWebEngine.
- "Newton" and the drawing have had no trademark or reverse-image search; do both before selling.
- Confirm with engineering: layer-shell from PySide6, GlobalShortcuts portal binding, Do Not Disturb API.
- Test on target: keyboard-only pass, 125% and large text, both themes, reduced motion, GPU/CPU while animating.
- Wireframe names, times and figures are illustrative.
