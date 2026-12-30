# JEE 2027 facts and learning design (researched 30 Dec 2026)

Companion files: `syllabus.json` (ships in the app), `tutor-prompts.md`.
"Official" means read from an NTA / JEE Advanced page or PDF on the date above.

## 1. JEE Main 2027 (NTA) - announced

| Item | Value (official bulletin and FAQ) |
|---|---|
| Session 1 | 20, 21, 22, 23, 24 and 28 January 2027 |
| Session 2 | 2-7 April 2027; applications 5 Jan - 3 Feb 2027 |
| Admit card / city slip | S1 card 13 Jan (slip scheduled 30 Dec 2026); S2 slip 12 Mar, card 25 Mar |
| Shifts | 09:00-12:00 and 15:00-18:00 |
| Paper 1 (B.E./B.Tech) | CBT, 3 h, 75 questions, 300 marks |
| Per subject (M, P, C) | Section A: 20 MCQ. Section B: 5 numerical (answer rounded to nearest integer) |
| Marking, both sections | +4 correct, -1 wrong, 0 unanswered |
| Ranking | Percentile-normalised NTA score; best of the two sessions counts |
| Calculator | Not allowed |

## 2. JEE Advanced 2027 (IIT Delhi)

- **Announced:** exam on **Sunday 23 May 2027**. Eligibility: among the top 2,50,000 in JEE Main 2027 B.E./B.Tech (plus age/attempt/Class 12 criteria).
- **Not yet announced:** paper pattern, marking scheme, information brochure. The official syllabus page says "Coming soon".
- **Press reports only** (not found on the jeeadv.ac.in pages checked): a basic on-screen calculator is new for 2027.

**2026 reference pattern, not a promise for 2027** (official 2026 papers): two compulsory CBT papers, 180 marks each. Duration 3 h each is from a search summary of the official poster, whose link now fails.

| Section type | Marking | Paper 1 per subject | Paper 2 per subject |
|---|---|---|---|
| Single correct | +3 / -1 | 4 Q | 4 Q |
| One or more correct | +4; partial +3/+2/+1; -1 if any wrong option | 4 Q | 5 Q |
| Numerical (2 decimals) | +4 / 0 | 4 Q | 5 Q |
| Matching list (MCQ) | +4 / -1 | 4 Q | - |
| Numerical, question stems | +2 / 0 | - | 4 Q |

The mix changes year to year, so the app should not hard-code Advanced marking.

**Guessing arithmetic** (tell the student, do not guess at it):
- Main MCQ, blind guess: 0.25x4 - 0.75x1 = +0.25 expected; one option eliminated: +0.67. High variance.
- Main numerical: a blind guess is almost surely -1. Skip it.
- Advanced 2026 single correct: blind expectation 0. Multi-correct: mark only options you can justify.

## 3. Syllabus data

- Union of the official **JEE Main 2027** syllabus and the official **JEE Advanced 2026** syllabus (latest published; it states it is unchanged from 2025). **Re-check when the 2027 Advanced syllabus appears.**
- 81 app chapters (finer than Main's 54 units); topic wording is our own.
- The requested JSON shape has no exam field. If the app needs one:
  - Advanced only: `che-states che-solid-state che-surface che-hydrogen che-s-block che-metallurgy che-environmental che-polymers che-everyday`
  - Main only (mostly): `phy-electronics phy-magnetism che-purification`
  - Advanced-only topics inside shared chapters include: Doppler effect, blackbody and cooling laws, Carnot engine, damped/forced oscillation, radioactivity, X-rays, circuit transients, plane equations, triple products, tangents and normals, Rolle/LMVT, trigonometric equations, logarithms.

## 4. Evidence on what moves scores

| Practice | Evidence | Limits | App feature |
|---|---|---|---|
| Retrieval practice | Tests beat restudy on delayed tests (Roediger and Karpicke 2006; Adesope 2017). Rated high utility (Dunlosky 2013) | Needs feedback; rereading feels better than it is | Attempt before seeing; blank re-solves |
| Spacing | Best gap grows with time to the test: about 20-40% of a 1-week delay, 5-10% of 1 year (Cepeda 2008) | Fact learning, not JEE problems | Exam-date-aware review queue |
| Interleaving | Grade 7 RCT: 61% vs 38% on delayed test, d=0.83 (Rohrer 2020) | Young students; extrapolation | Mix chapters in revision sets |
| Worked examples, then fading | Maths meta-analysis g=0.48 (Barbieri 2023) | Benefit reverses as skill grows (Kalyuga 2003) | Full solutions for new topics, hints later |
| Try first, then teach | Problem-solving-first g=0.36 (Sinha and Kapur 2021) | Needs some prior knowledge | Ask for an attempt or first idea |
| Self-explanation | Prompts help, g=0.55 (Bisra 2018) | May not add to worked examples (Barbieri 2023) | "Why is this step valid?" |
| Step-based tutoring | d=0.76 vs human 0.79 (VanLehn 2011); median 0.66 (Kulik and Fletcher 2016) | Smaller gains on standardised tests (Kulik and Fletcher) | Interact per step, not only final answer |

**Hints.** Hints help only if not mined for the answer. "Gaming" hint and feedback systems correlated strongly with lower post-test scores (Baker 2004). Coaching help-seeking changed behaviour but not learning (Aleven 2016), so limit the ladder structurally rather than lecturing.
Design: nudge, then method, then next step; require a reply between levels; full solution is a deliberate mode switch logged as "helped".

**Error logs.** Making errors and then getting corrective feedback aids learning, and confidently held errors are corrected especially well (Metcalfe 2017). I found no strong trial of error logs themselves; using them is an inference from this plus retrieval and spacing. Log: chapter, error type (concept, formula, setup, algebra/arithmetic, sign/units, misread, time, guess), confidence, and the question for a later blank re-solve.

**Metacognition.** The EEF rates it high impact (about +7 to +8 months, mostly school-age evidence). App: ask confidence (1-3) before checking; show confidence vs accuracy; ask "what will you do differently?" in one line.

**Not established:** I found no controlled study of JEE score gains from any of this. Timed past papers and time/negative-marking strategy are sensible exam preparation, not proven effect sizes. **Do not sell the app with a promised score increase.**

## 5. What AI tutors get wrong

1. **Offloading.** About 1,000 Turkish high-school students: plain GPT-4 raised practice grades 48% but lowered later unaided grades 17%; a guard-railed tutor raised practice 127% and largely avoided the harm (Bastani, PNAS 2025; an erratum exists, contents not checked). It did not show a gain on the unaided exam.
2. **Displacing study.** Maryland RCT, 2,379 undergraduates: access to a course AI tutor lowered final grades 0.37 SD (Liu 2026, working paper).
3. **Looking better without knowing more.** ChatGPT users improved essay scores but not knowledge or transfer (Fan 2025, "metacognitive laziness").
4. **Missing the mistake.** Models struggle to locate the first wrong step, even with a reference solution (arXiv 2509.01395; Daheim 2024).
5. **Solving is not teaching.** Solving ability does not imply tutoring skill; long dialogues are harder (MathTutorBench 2025).
6. **It can work** with design: Harvard physics RCT (n=194), about 0.73-1.3 SD over active class for two lessons, with prompts that included step-by-step solutions (Kestin 2025). A supervised LearnLM trial (n=165, preprint) was at least as good as human tutors; humans checked every message.

**Product requirements**
- Attempt-first by default; answers are a choice, not the first output.
- Every revealed solution schedules an unaided re-solve.
- Report unaided accuracy and delayed re-solve success, not minutes or message count.
- Prompt-level self-checking is weak protection. Verify numerics by code (e.g. SymPy) and, for Find the Mistake, solve independently in a separate call first.
- Let the student flag a wrong answer; keep answer keys from official papers where licensed.

## 6. Scheduling algorithm (use this first)

One review item per mistake, saved question or formula. New item: step 0, due tomorrow. On review the question is shown without the solution. Outcomes: `wrong`, `helped` (needed any hint), `shaky` (correct but slow or unsure), `solid`.

```python
from datetime import date, timedelta
LADDER = [1, 3, 7, 14, 30, 60]  # days

def schedule(step, outcome, today, exam_date):
    """outcome: 'wrong' | 'helped' | 'shaky' | 'solid'. Returns (step, due)."""
    if outcome == "wrong":
        step = 0
    elif outcome == "helped":
        step = max(step - 1, 0)
    elif outcome == "solid":
        step = min(step + 1, len(LADDER) - 1)
    gap = LADDER[step]                      # 'shaky' keeps the same step
    days_left = (exam_date - today).days
    if days_left > 0:
        gap = min(gap, max(1, days_left // 5))
    return step, today + timedelta(days=gap)
```

The ladder and the `days_left // 5` cap are design choices informed by Cepeda, not validated values. `exam_date` is the next exam the student targets.
Daily queue: due items, most overdue relative to gap first; cap by time budget; avoid two in a row from one chapter.
Weak-chapter score (heuristic): `m = 0.8*m + 0.2*x`, x = 1 wrong, 0.7 helped, 0.3 shaky, 0 solid; show only after 3 attempts.

**FSRS (optional later).** Licences read from the repositories: `py-fsrs` MIT, `ts-fsrs` MIT, `fsrs-rs` BSD-3-Clause; all usable commercially if the notices ship with the app. `py-fsrs` 6.3.5 needs Python 3.10+ and only `typing-extensions`; its optimizer extra pulls PyTorch (skip on a 7.5 GB machine). It supports `maximum_interval` and `desired_retention`. It models recall of cards, so it suits formulae and facts better than multi-step problems.

## Sources

Official
- Main syllabus: https://cdnbbsr.s3waas.gov.in/s3f8e59f4b2fe7c5705bf878bbd494ccdf/uploads/2026/10/20261024683680768.pdf
- Main bulletin: https://cdnbbsr.s3waas.gov.in/s3f8e59f4b2fe7c5705bf878bbd494ccdf/uploads/2026/10/202610241890224107.pdf
- Main FAQ: https://cdnbbsr.s3waas.gov.in/s3f8e59f4b2fe7c5705bf878bbd494ccdf/uploads/2026/11/202611201718701424.pdf
- https://jeemain.nta.nic.in/ and https://jeemain.nta.nic.in/public-notices/
- https://jeeadv.ac.in/ , https://jeeadv.ac.in/eligibility.html , https://jeeadv.ac.in/syllabus.html
- https://jeeadv.ac.in/documents/jee-advanced-2026-syllabus.pdf
- https://jeeadv.ac.in/past_qps/2026_1_English.pdf , https://jeeadv.ac.in/past_qps/2026_2_English.pdf

Press (calculator): https://www.aninews.in/news/national/general-news/jee-advanced-2027-to-be-held-on-may-23-candidates-to-get-on-screen-basic-calculator-for-first-time20261113184442/

Research
- Roediger, Karpicke: https://pubmed.ncbi.nlm.nih.gov/16507066/ ; Adesope: https://doi.org/10.3102/0034654316689306
- Dunlosky: https://pubmed.ncbi.nlm.nih.gov/26173288/ ; Cepeda: https://doi.org/10.1111/j.1467-9280.2008.02209.x
- Rohrer: https://doi.org/10.1037/edu0000367 ; Barbieri: https://doi.org/10.1007/s10648-023-09745-1
- Kalyuga: https://doi.org/10.1207/S15326985EP3801_4 ; Sinha, Kapur: https://doi.org/10.3102/00346543211019105
- Bisra: https://doi.org/10.1007/s10648-018-9434-x ; VanLehn: https://doi.org/10.1080/00461520.2011.611369
- Kulik, Fletcher: https://doi.org/10.3102/0034654315581420 ; Baker: https://doi.org/10.1145/985692.985741
- Aleven: https://doi.org/10.1007/s40593-015-0089-1 ; Metcalfe: https://pubmed.ncbi.nlm.nih.gov/27648988/
- EEF: https://educationendowmentfoundation.org.uk/education-evidence/teaching-learning-toolkit/metacognition-and-self-regulation
- Bastani: https://doi.org/10.1073/pnas.2422633122 ; Kestin: https://doi.org/10.1038/s41598-025-97652-6
- Liu: https://edworkingpapers.com/sites/default/files/ai26-1598.pdf ; Fan: https://doi.org/10.1111/bjet.13544
- https://arxiv.org/abs/2509.01395 , https://arxiv.org/abs/2407.09136 , https://arxiv.org/abs/2502.18940 , https://arxiv.org/abs/2512.23633

Code licences
- https://github.com/open-spaced-repetition/py-fsrs , https://github.com/open-spaced-repetition/ts-fsrs , https://github.com/open-spaced-repetition/fsrs-rs
