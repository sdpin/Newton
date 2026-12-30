# Roadmap

A proposal, to be adjusted. The order matters more than the list: prove it works, then make it
teach well, then add things.

One date shapes the plan: **JEE Main 2027 Session 1 starts on 20 January 2027.** If a student
will use Newton before then, stop adding features once step 1 is done and only fix bugs until
their exam is over.

## Where we are

Version 0.1.0 has the features built and checked headlessly, against a fake AI provider. It has
not yet answered a question from a real provider, and its desktop behaviour has not been
checked by a person.

| Step | Needs from the owner | Work in the code |
|---|---|---|
| 1. Prove it | A real API key, an hour of use, what broke | Fix it |
| 2. Good answers | Pick the past papers; spot-check scoring | Test harness, run, tune prompts |
| 3. Installable | Licence, who it is for | First-run screen, packaging, backup |
| 4. Deeper study | Which of the three matters most | Build it |

## 1. Prove it on a real desktop (next)

Nothing else counts until this passes.

- Add a real key and ask ten real questions, including diagrams and handwriting
- Work through section 3 of [TESTING.md](TESTING.md): shortcuts, capture, Lens, mascot, full screen
- Fix what breaks

**Done when:** every row in that table behaves, and a week of normal use produces no crash.

## 2. Make sure the answers are good

The most important quality measure, and still unmeasured.

- Collect about 30 past JEE questions with official answers across the three subjects
- Run them through each provider and model worth using; record right, wrong and why
- Adjust tutor prompts, default model and thinking level from the results
- Show plainly in the chat when an answer was not checked

**Done when:** we can say how often each recommended model is right, from our own run.

## 3. Ready for someone else to install

- Choose a licence
- First-run screen: add a key, grant shortcuts, choose one of the eight mascots
- Clean-machine test of `install.sh` and `uninstall.sh`; an AUR package
- Automatic periodic backup
- Decide what under-18 users get, since Gemini is not an option for them
- Legal review of the privacy notice

**Done when:** a new person can install and ask a first question without help.

## 4. Deeper study features

- Revision built from mistakes, with spacing that adapts to results
- Mock test analysis: time per question, negative marking, weak chapters
- Formula sheets generated from your own notes and saved answers

## 5. Later

- Voice input
- Google Search grounding for research (needs a billed Gemini key)
- Mascot moods for "needs you", "something failed" and being carried; accessories
- Calendar sync, more plugins

## Known gaps

- Real provider APIs, including PDF input, are untested
- Mascot movement has been checked only as still frames, not watched on a real desktop
- Cancelled answers do not count towards the monthly token limit
- A cut-off stream from an OpenAI-compatible server is treated as complete
- The weekly report judges weakness by chapter, not by concept
