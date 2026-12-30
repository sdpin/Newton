# Mascot design research (checked 2026-12-30)

Outcome: a soft, dimensional style was chosen and built in `newton/core/mascots.py`. The checklist
below is the brief it was judged against, not a status list.

Scope: restyle `newton/core/mascots.py` and `newton/ui/qml/Mascot.qml`. Original characters only.

## Sources

**OpenAI hatch-pet skill** (verified) https://github.com/openai/skills/blob/main/skills/.curated/hatch-pet/SKILL.md
- Style presets: pixel, plush, clay, sticker, flat-vector, 3d-toy, painterly, brand-inspired, auto. One style, held consistent.
- Compact whole-body silhouette; details readable at pet size; identity or style drift between states is a blocker.
- Idle is calm (breathing, tiny blink, slight bob) but must not look inert. Waiting differs from idle and review.
- Poses carry meaning: wave with a limb, jump by body position, review by lean or head tilt.
- No speed lines, glows, halos, detached symbols, or shadows inside sprites (atlas rules; our live shadow is a separate choice).

**Its row timings** (verified) https://github.com/openai/skills/blob/main/skills/.curated/hatch-pet/references/animation-rows.md
- Nine states: idle, running-right/left, waving, jumping, failed, waiting, running, review. Cells 192x208, atlas 8x9.
- Frames 110-320 ms, last frame held longer. Idle: 280,110,110,140,140,320 (1.1 s). Jump 0.84 s, wave 0.7 s.

**Pets docs** (verified) https://learn.chatgpt.com/docs/pets
- Status is Running, Needs input, Ready, Blocked. Reduced motion shows a still frame.

**Duolingo** (verified blog posts)
- https://blog.duolingo.com/shape-language-duolingos-art-style/ : few, well-placed shapes; rounded over pointed; clear silhouette; exaggerate key features; only needed detail.
- https://blog.duolingo.com/building-character/ : simple geometry, detached feet, big eyes, a unique animation per character.
- https://blog.duolingo.com/how-to-draw-duo-the-owl : white eye, dark pupil, small top-left highlight; slight left/right asymmetry.
- Unverified (search excerpt only; the page now redirects to the blog): design.duolingo.com/illustration/characters asks for geometric "pill" eyes and about 15 shapes per illustration.

**Rive** https://rive.app/docs/editor/state-machine/overview (verified)
- States, conditional transitions that blend, and parallel layers (blink on its own layer, over any pose).
- Designer post (not official): few states; one-shots return to idle; check small-size readability.
  https://dev.to/uianimation/rive-character-animation-for-mobile-apps-a-production-ready-design-and-state-machine-breakdown-5e3m

**Animation principles** (verified) https://www.adobe.com/creativecloud/animation/discover/principles-of-animation.html
- Squash and stretch at constant volume, anticipation, follow-through, arcs, ease in/out, secondary action, appeal; avoid identical mirrored sides.

**UI timing** (verified) https://www.nngroup.com/articles/animation-duration/
- Most motion 100-500 ms; feedback about 100 ms; larger change 200-300 ms; exits shorter than entries; ease-out by default.

**Baby schema** (verified) https://www.frontiersin.org/journals/psychology/articles/10.3389/fpsyg.2021.674456/full
- Large head, high forehead, large eyes read as cute. The study itself tested eye size: larger was rated cuter.

## Why ours looks dated (from the presets render and code)
- One flat fill per body: no light, shade, or edge. It reads as clip art, and dark presets will sink into dark wallpapers.
- The shadow is a hard grey pill below the body (y 113 vs body 111): looks like a progress bar, and the pet floats.
- Eyes are small blank white capsules (8x15 on an 80-wide body): no pupil, catchlight, lids, or brows.
- Mouth is a hairline (3 units, 2.25 px at the 96 px default) set far below the eyes.
- No hands or feet, so no gestures. Idle, hover, thinking and celebrating look almost identical as stills.
- Muddy mid-value colours; pasted-on extras (thin whiskers, pink blush ovals, badge-like dot, system-font "z z").

## Checklist, in priority order
Units are the 128 canvas. Numbers below are our design judgement unless a source is named above.
Pick one style for all eight presets: soft flat-vector "sticker" (cheap, scales, matches SVG and QML).

### P0: the look
- [ ] Light from top-left everywhere. Body gradient: highlight (+12% lightness, warmer), base, shade (-15%, cooler).
- [ ] One crisp inner shade crescent bottom-right and one small gloss top-left. No more layers than that.
- [ ] Outline 3 units, a deep tint of the body colour (never pure black), round joins. Test a thin light keyline for dark wallpapers.
- [ ] Contact shadow: radial-gradient ellipse, about 60 x 9, centred at the feet; shrinks and fades as the pet hops.
- [ ] Brighter body colours (OKLCH L about 0.65-0.78, chroma 0.10-0.16); keep one accent per character.
- [ ] Silhouette: body about 80 wide x 80-86 tall, wider at the base, one signature feature per preset that reads in solid black.
- [ ] Face low and compact: eye line 52-60% down the body, eye centres 26-30 apart, mouth 8-11 below the eyes.
- [ ] Eyes 12-14 wide x 15-18 tall: dark ink, large catchlight top-left plus a small one bottom-right.
  On dark bodies put them on a light face patch (preferred) or add a white sclera.
- [ ] Mouth: 3.5 units, dark; open mouth has a dark inside and a tongue. Blush soft, low-opacity, or none.

### P1: body and states
- [ ] Two stub hands and two feet as separate parts with pivots (detached is fine). Cat paws, robot mitts, sprout leaf-hands.
- [ ] Give each part a per-mood transform (x, y, angle) in the data, replacing the single `wiggle` angle.
- [ ] Each mood must be recognisable as a still, using eyes + mouth + pose:

| Mood | Eyes and mouth | Pose |
|---|---|---|
| idle | open, small smile | hands resting |
| hover | wider, open smile | one hand waves, 5 deg lean |
| listening | wide, small "o" | lean in, hand to side of face |
| thinking | look up-side, flat mouth | hand at chin, head tilt 6 deg |
| responding | open, talking mouth | alternating hand gesture |
| celebrating | happy arcs, big mouth | both hands up, jump |
| sleeping (focus) | closed curves | slumped, slow breath, drawn z shapes |

- [ ] New moods to consider: needs-input, ready (unread), error/blocked, being dragged (dangling feet).
  Consider a separate "studying with you" pose for focus time instead of sleep.

### P1: motion
- [ ] Blink: close 60 ms, hold 40, open 90; every 3-7 s at random; sometimes double.
- [ ] Idle breath: scaleY 1.025 / scaleX 0.99, about 1.4 s in-out, as a one-shot every 5-8 s. This keeps the code's
  "nothing loops while idle" GPU rule while avoiding an inert pet.
- [ ] Mood change 220-300 ms in, about 200 ms out, ease-out; a small overshoot (OutBack) only on pose changes.
- [ ] Jump: anticipate 100 ms (y 0.90, x 1.08), rise 180 (y 1.10), fall 200, land squash 90, settle 160.
- [ ] Follow-through: ears, leaf, antenna lag the body by 60-90 ms and overshoot once. Hands move on arcs.
- [ ] Transforms and opacity only; keep path data and gradients static. Reduced motion shows the posed still.

### P2: finish and QA
- [ ] Replace the status dot with a pose cue; if kept, attach it to the character (antenna tip, leaf bud).
- [ ] Keep `mascots.svg()` and `Mascot.qml` in step for gradients, parts and poses (use unique SVG gradient ids).
- [ ] Contact sheet: every preset x mood at 56, 96, 180 px on light, dark and busy backgrounds.
- [ ] Pass: moods told apart without labels, silhouettes told apart in black, no clipping at hop height.
- [ ] Do one preset end to end first, get the user's approval, then roll the rig out to the other seven.
