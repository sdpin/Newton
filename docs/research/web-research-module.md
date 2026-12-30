# Web research module (Gemini first)
Checked 2026-12-30. **VERIFIED** = read on an official page or run on this machine that day. **UNVERIFIED** = secondary source, legal reading, or not run. No Gemini key was available: **no Gemini call has been made**.

## Decide these before building
1. **Under-18 ban.** Gemini API terms: you will not use the Services in an app "directed towards or is likely to be accessed by individuals under the age of 18". Google Cloud terms s.20(d) say the same, so moving to Google Cloud does not help. A Class 12 JEE app is very likely to be accessed by under-18s. **VERIFIED** (terms); that it covers this product is a legal reading. Options: ship Gemini only for an adults-only edition with real age assurance; get Google's written permission (no route found); or use a provider that allows minors with safeguards (Anthropic; OpenAI only with zero data retention for personal data of users under the consent age; see security.md). Everything Gemini below assumes this is resolved.
2. **No free grounding for current models.** Free tier shows "Not available" for Google Search grounding on Gemini 3/4 text models, and the terms list API grounding as a Paid Service. Billing setup is usually a USD 5 prepay. **VERIFIED**. The exception (`gemini-2.5-flash-lite`, 500/day) is limited to accounts that already used 2.5 models: do not design on it. (Live voice models list free grounding; they are WebSocket-only and were not evaluated.)
3. **Grounded output is display-only.** No caching, analysing, learning from it, or using its links to fetch pages. So no quote verification, flashcards or auto-notes from grounded answers. **VERIFIED** (terms).

## Decisions
1. Gemini **Interactions API** (`POST /v1beta/interactions`), stdlib HTTP, always `"store": false` (default is to store: 55 days paid, 1 day free). `generateContent` is now called legacy. **VERIFIED**
2. **Lane A, "Google search"** (billing enabled): grounded calls, shown as returned, with Search Suggestions. Default "Quick" = 1 call; "Deep" = planner, up to 3 parallel grounded readers, synthesiser.
3. **Lane B, "Open sources"** (free key, or anything to be saved or checked): Wikipedia, optionally Brave/Tavily/SearXNG; our own fetch, readers, quote check, synthesiser. Gemini does the model calls.
4. Model is a setting. Default `gemini-3.5-flash-lite` (USD 0.30 in / 2.50 out per MTok); optional `gemini-helium` (1.50 / 7.50). `gemini-3.8-flash` doubles to 1.50 / 7.50 on 2027-01-01. **VERIFIED**
5. Label Lane A "sources reported by Google" and Lane B "quote checked". Neither means "fact checked".

## Gemini grounding facts (all VERIFIED on the docs unless marked; ai.google.dev now redirects to aistudio.google.com/docs)
| Topic | Fact |
|---|---|
| Request | `tools: [{"type":"google_search"}]`; header `x-goog-api-key`, `Api-Revision: 2026-05-20`. Only option is `search_types`: **no domain filter and no max-searches cap** |
| Response | `steps[]`: `google_search_call.arguments.queries`; `google_search_result.result[].search_suggestions` (HTML); `model_output.content[].annotations[]` of `url_citation{url,title,start_index,end_index}` |
| **Offsets** | **UTF-8 bytes** (API reference). The guide's Python sample slices characters, which misplaces citations after τ, ω or Hindi text |
| Older API | `candidates[0].groundingMetadata`: `webSearchQueries`, `searchEntryPoint.renderedContent`, `groundingChunks[].web.{uri,title}`, `groundingSupports[].segment` + `groundingChunkIndices` |
| Source URLs | Old API examples are `vertexaisearch.cloud.google.com` redirects with the domain as title. Treat every URL as opaque; open only on user click; never resolve or fetch. Expiry and Interactions URL form: **UNVERIFIED** |
| Display | Answer only to the user who asked, with its Search Suggestions, unmodified; no other content mixed in; no interstitial or click tracking. Inline citation markers follow Google's own guide. Render the suggestion HTML/CSS in a locked-down web view (rendering in Qt **UNVERIFIED**) |
| Storage | Answer text may be kept up to 2 years in that user's chat history, to show it back. Do not persist suggestions, links or metadata (cautious reading). Users may copy by hand |
| Google's retention | Grounding: prompts and output kept 30 days, even with `store:false` |
| Quota, paid | 5,000 search **queries**/month free across Gemini 3+, then USD 14 per 1,000. One request can run several. 1,500 grounded requests/day/project. Retrieved text is not billed as input tokens; thinking is billed as output |
| Free-tier rate limits | Numbers no longer published; shown per project in AI Studio. RPD resets at midnight Pacific |
| Free-tier data | Used to improve Google products; human reviewers may read it |

## Lane A: planner, readers, synthesiser
The terms allow resubmitting grounded text "via a function call to obtain a refined or improved Grounded Result", provided interim text is used for nothing else, is deleted, and suggestions/links are shown with the final one (max 5 suggestions). So the pipeline is one function-calling exchange:

1. **Planner**: input = the user's topic only; tools = one function `research(question)`, **no search**. It returns 1-3 calls.
2. **Readers**: one call per sub-question, `google_search` only, in parallel (`ThreadPoolExecutor(3)`).
3. **Synthesiser**: send `[user_input, ...planner steps unchanged (keep id and signature), function_result per call]` with `google_search` and the function declared.
4. If the final output has citations, show it with all sources and suggestions (first 5). If not, show the reader answers as separate unmodified sections. Then drop interim text.

Whether step 3's output counts as a "refined Grounded Result" is **UNVERIFIED**: get it reviewed, or ship step 4's separate sections only. Mixing built-in tools with functions is in preview.
```json
{"model":"gemini-3.5-flash-lite","store":false,
 "system_instruction":"Call research 1 to 3 times at once, one distinct sub-question each.",
 "input":[{"type":"user_input","content":"rotational motion for JEE Advanced"}],
 "tools":[{"type":"function","name":"research","description":"Search one sub-question",
           "parameters":{"type":"object","properties":{"question":{"type":"string"}},"required":["question"]}}],
 "generation_config":{"thinking_level":"low","max_output_tokens":1024}}
```
Parsing and byte-safe citation markers (run against a hand-made response, not a live one):
```python
def read_steps(resp):
    blocks, sugg, queries = [], [], []
    for st in resp.get("steps", []):
        if st["type"] == "google_search_call": queries += st.get("arguments", {}).get("queries", [])
        if st["type"] == "google_search_result":
            sugg += [r["search_suggestions"] for r in st.get("result", []) if r.get("search_suggestions")]
        if st["type"] == "model_output":
            blocks += [(c["text"], [a for a in c.get("annotations", []) if a.get("type") == "url_citation"])
                       for c in st.get("content", []) if c.get("type") == "text"]
    return blocks, sugg, queries

def add_markers(text, annotations, sources):          # sources: url -> (n, title)
    raw, marks = text.encode(), {}
    for a in annotations:
        url, end = a.get("url", ""), a.get("end_index", -1)
        if not url.startswith("https://") or not 0 < end <= len(raw): continue
        n = sources.setdefault(url, (len(sources) + 1, a.get("title", "")))[0]
        while end < len(raw) and raw[end] & 0xC0 == 0x80: end += 1   # never split a character
        marks.setdefault(end, set()).add(n)
    for end in sorted(marks, reverse=True):
        raw = raw[:end] + "".join(f"[{n}]" for n in sorted(marks[end])).encode() + raw[end:]
    return raw.decode()
```

## Hard caps (app-side; defaults, user can lower)
| Cap | Lane A (paid) | Lane B (free) |
|---|---|---|
| Model calls per run | Quick 1; Deep 5 (1+3+1) | 5 (1+3+1) |
| Grounded requests | 4 per run, **30 per day** (about 4,500 queries/month at an assumed 5 each) | 0 |
| Monthly search queries | stop at 4,500, counted from `usage.grounding_tool_count` | search API: 4 per run |
| Requests per minute | 10 | **5**; 100 per day (guesses: set from AI Studio) |
| Output tokens | planner 1024, reader 2048, synth 4096 | 1024 / 1500 / 2500 |
| Tokens and money per run | 60k in, 12k out, USD 0.10 tokens (grounding fees are extra) | 60k in, 12k out |
| Sources / time | Google decides / 90 s | 3 fetched, 24k chars each, 2 MB each / 150 s |

Reserve budget before each call (`len(prompt.encode())//3 + 200` input plus `max_output_tokens`), settle from `usage.total_input_tokens`, `total_output_tokens`, `total_thought_tokens`. On 429 honour `Retry-After` or back off, one retry, then return partial results. Disable the button while running.

## Lane B: verifiable pipeline
topic -> planner (up to 4 queries, shown to the user) -> Wikipedia + optional search -> fetch -> readers (no tools, JSON `response_format` of `{claim, quote}`) -> code checks quotes -> synthesiser sees only passing pairs, returns `[{text, cites}]` -> code renders citations. Blocks without a cite are labelled "not from sources". The planner never sees web text. On the free tier send no search-provider snippets to Gemini (they may be used for training, which Brave forbids; **UNVERIFIED** reading).

Quote check (run). `source["text"]` is `" ".join(page.split())`; id, URL and hash are set by code, never by the model:
```python
NUM = re.compile(r"\d+(?:\.\d+)?")
def verify(source, claims):
    good = []
    for c in claims[:8]:
        q, claim = " ".join(str(c.get("quote", "")).split()), str(c.get("claim", ""))[:400]
        start = source["text"].find(q)
        if start < 0 or not 30 <= len(q) <= 400: continue
        good.append({"claim": claim, "quote": q, "url": source["url"], "sha256": source["sha256"],
                     "start": start, "end": start + len(q),
                     "numbers_not_in_quote": sorted(set(NUM.findall(claim)) - set(NUM.findall(q)))})
    return good
```
It proves the quote is on the page, not that the claim follows. Show the quote beside the claim.

**Fetching** (prototype passed: loopback, metadata, decimal, mapped and NAT64 addresses blocked; public page fetched). Code is in security.md, "SSRF". HTTPS:443 only, validated IP pinned, at most 3 redirects each rechecked, total deadline, 2 MB decompressed cap. The SSRF check applies to result URLs, not the user's own SearXNG address.

**Formulas (tested, important).** Wikipedia's `prop=extracts&explaintext` turned I = L/ω into "I=Lω": physically wrong. Use `GET https://en.wikipedia.org/w/rest.php/v1/page/{title}/with_html` (returns `html`, `latest.id`, `license`) and linearise MathML with `html.parser`, which gave "I = L/ω":
```python
def lin(n):                                   # node = str or (tag, children), built inside <math>
    if isinstance(n, str): return n.strip()
    tag, kids = n
    k = [lin(c) for c in kids if not (isinstance(c, str) and not c.strip())]
    g = lambda s: s if len(s) <= 1 or s.isalnum() else f"({s})"
    if tag == "mfrac" and len(k) == 2: return f"{g(k[0])}/{g(k[1])}"
    if tag in ("msup", "msub") and len(k) == 2: return f"{g(k[0])}{'^' if tag == 'msup' else '_'}{g(k[1])}"
    if tag == "msubsup" and len(k) == 3: return f"{g(k[0])}_{g(k[1])}^{g(k[2])}"
    if tag == "msqrt": return f"sqrt({' '.join(k)})"
    if tag == "mover" and len(k) == 2: return f"over({k[0]}, {k[1]})"
    return " ".join(x for x in k if x)
```
Around it: skip script/style/nav/aside/footer, reference superscripts and hidden elements (`hidden`, `aria-hidden`, `display:none`); write HTML `<sup>/<sub>` as `^()`/`_()`. CSS-class hiding is not detected, so page text stays untrusted.

**Robots and rate.** Parse with `urllib.robotparser` after fetching through the safe fetcher (its own `read()` has no address checks). 4xx = allow, 5xx = disallow, cache at most 24 h, follow 5 redirects (RFC 9309). One request per host at a time. Documented APIs follow their API policy, not crawl rules (Wikipedia's robots.txt disallows `/w/`). Wikimedia: descriptive User-Agent with the vendor's contact, never the student's; 200 requests/min compliant, 10 unidentified; honour `Retry-After`. **VERIFIED**

## Optional search fallbacks (Lane B only)
| Option | Price | Request | Terms that matter |
|---|---|---|---|
| Wikipedia (default) | free | `/w/api.php?action=query&list=search&srsearch=..&format=json` (run) | CC BY-SA 4.0: link, credit, note licence |
| Brave | USD 5/1k; USD 5 credit/month | `GET https://api.search.brave.com/res/v1/web/search?q=` + `X-Subscription-Token` -> `web.results[]` | Transient storage only; storing or training needs a custom plan; no AI improvement with results |
| Tavily | 1,000 credits/month free; then USD 0.008 | `POST https://api.tavily.com/search` + `Bearer`, `{query,max_results}` -> `results[]` | Account holder 18+; "internal business purposes"; may use your inputs |
| SearXNG | free, self-host (AGPL-3.0) | `GET /search?q=..&format=json`; JSON off by default (403); limiter needs Valkey | Upstream engines' terms **UNVERIFIED**; do not bundle without licence review |

Keys are the user's own; never ship a vendor key. Other native tools, if Gemini is ruled out: **Anthropic** `web_search_20250305` with `max_uses`, `allowed_domains`; USD 10/1k; citations carry `cited_text` (up to 150 chars) and must be shown. **OpenAI** Responses `{"type":"web_search","filters":{...}}`; USD 10/1k plus tokens; `url_citation` offsets point into the answer, not the source; links must be clickable. **VERIFIED**

## Still open
- Live Gemini test with a paid key: response shape, URL form, suggestion rendering, queries per request.
- Legal review: under-18 clause; step 3 resubmission; "professional or business purposes, not for consumer use" against a student product; who is the app operator when users bring keys.
- JEE syllabus and NCERT pages are PDFs; none were fetched. PDF handling is in security.md.

## Sources
- https://ai.google.dev/gemini-api/docs/google-search (and `?generate-content=true`), /docs/terms, /docs/pricing, /docs/rate-limits, /docs/interactions-overview, /docs/tool-combination, /docs/models, /docs/billing
- https://ai.google.dev/api/interactions-api , https://ai.google.dev/api/generate-content , https://cloud.google.com/terms/service-terms
- https://api-dashboard.search.brave.com/documentation/pricing , /terms-of-service , /api-reference/web/search/get , https://brave.com/search/api/
- https://docs.tavily.com/documentation/api-credits , /documentation/api-reference/endpoint/search , https://www.tavily.com/terms
- https://docs.searxng.org/dev/search_api.html , /admin/searx.limiter.html , https://github.com/searxng/searxng
- https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool , https://developers.openai.com/api/docs/guides/tools-web-search , /api/docs/pricing
- https://www.mediawiki.org/wiki/Wikimedia_APIs/Rate_limits , https://foundation.wikimedia.org/wiki/Policy:Wikimedia_Foundation_User-Agent_Policy , https://www.rfc-editor.org/rfc/rfc9309.html
