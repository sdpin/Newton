# Provider age terms (checked 2026-12-30; engineering research, not legal advice)

| Provider | API key holder age | Under-18 end users | Source |
|---|---|---|---|
| Gemini API | 18+ | **Banned**, including apps likely to be accessed by under-18s | [1] |
| Anthropic API | Could not verify (no age clause in Commercial Terms) | Allowed with safeguards; but terms are "not for consumer use" | [2] |
| OpenAI API | Could not verify (none found in Services Agreement) | Allowed with parent/guardian consent and safeguards; see data condition | [3] |
| OpenRouter | 18+ | Could not verify; no permission found, and each model's terms also apply | [4] |
| Ollama (local) | MIT software: none; ollama.com terms: 18+ | Nothing sent to a provider; terms wording is ambiguous | [5] |

## Decisive quotes

**[1] Gemini API Additional Terms**, effective March 23, 2026: https://aistudio.google.com/docs/terms
> "You must be 18 years of age or older to use the APIs. You also will not use the Services as part of a website, application, or other service (collectively, "API Clients") that is directed towards or is likely to be accessed by individuals under the age of 18."

Same page: API use is "for professional or business purposes, not for consumer use."

**[2] Anthropic**
- Commercial Terms (govern API keys), effective Jun 17, 2025, https://www.anthropic.com/legal/commercial-terms: "Services under these Terms are not for consumer use."
- Usage Policy, effective Dec 8, 2026, https://www.anthropic.com/legal/aup: "Products serving minors, including organizations providing minors with the ability to directly interact with products that incorporate our API(s), must comply with the additional guidelines outlined in our Support article and all applicable laws."
- Support article, updated March 16, 2026, https://support.claude.com/en/articles/9307344: age verification, content filtering, monitoring/reporting, AI disclosure, child-safety law compliance.
- The 18+ Consumer Terms (Oct 8, 2025) say API keys fall under the Commercial Terms. A claude.ai account needs 18+ (https://support.claude.com/en/articles/13117299); it does not mention the API Console.

**[3] OpenAI**
- Services Agreement s.3.3(c), effective January 1, 2026, https://openai.com/policies/services-agreement/: Customer will not "allow minors to use OpenAI Services without consent from their parent or guardian".
- Under-18 guidance, undated, https://developers.openai.com/api/docs/guides/safety-checks/under-18-api-guidance: "You should not use OpenAI services to process any personal data of children under 13 or the applicable age of digital consent without first implementing zero data retention in our API."
- Same page: age-appropriate disclosures and content filters, monitoring and escalation, age assurance where required.
- The consumer Terms of Use (13+, parental permission under 18) do **not** cover the API: https://openai.com/policies/row-terms-of-use/
- Usage Policies, effective December 17, 2026: no exposing minors to age-inappropriate content.

**[4] OpenRouter Terms**, updated August 31, 2026: https://openrouter.ai/terms
> "You must be at least 18 years of age to use the Service."

**[5] Ollama**
- Terms, updated August 2026, https://ollama.com/terms: "You must be at least 18 years old to use our services." The "Service" is defined to include "software".
- Software licence (MIT, no age limit): https://github.com/ollama/ollama/blob/main/LICENSE
- Individual model licences (Gemma, Llama, Qwen etc.): not checked.

## India: DPDP Act 2023
Gazette text: https://egazette.gov.in/WriteReadData/2023/248045.pdf (11 August 2023)
- s.2(f): "child" means anyone under 18.
- s.3(c)(i): the Act does not apply to "personal data processed by an individual for any personal or domestic purpose".
- s.9(1), (3): a Data Fiduciary needs verifiable parental consent before processing a child's data, and may not track, behaviourally monitor or target ads at children.
- Our reading: with no author server, telemetry or uploaded logs, the authors likely determine no processing of the student's data. This is not settled; adding any of these would change it.
- Secondary sources say s.9 and the Rules' consent duties start about May 2027 (not verified against the Gazette).
- Our reading: India's "age of digital consent" is then 18, so OpenAI's zero-retention condition would cover every under-18 user.

## Recommendation for a user who says they are under 18
1. **Offer Ollama, local models only** (hide Ollama cloud models). Ask a parent to set it up, given the 18+ wording.
2. **Do not offer Gemini or OpenRouter.**
3. **Hold back OpenAI and Anthropic by default.** Enable only after legal review, with an adult's own key, recorded parental consent, AI disclosure, a child-safety system prompt, filtering and a report path. Open problems: OpenAI's zero-retention condition; Anthropic's "not for consumer use".
4. **Gemini affects the whole app:** an app aimed at Class 12 is "likely to be accessed" by under-18s, so an age gate alone may not make Gemini permissible even for 18-year-olds. Safest is to remove it from this app.
