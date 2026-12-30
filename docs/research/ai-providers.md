# AI provider research (checked 30 Dec 2026)

VERIFIED = seen on an official page or in a live probe on this date. UNVERIFIED = inference, estimate, legal reading or secondary source.
JSON examples use documented field names with illustrative values. No API key was available, so only the error bodies marked "probe" were run.

# GEMINI FIRST

## G0. BLOCKER: Gemini's terms do not allow this audience

Gemini API Additional Terms, effective 23 March 2026 (VERIFIED, exact quotes):
- "You must be 18 years of age or older to use the APIs. You also will not use the Services as part of a website, application, or other service (collectively, "API Clients") that is directed towards or is likely to be accessed by individuals under the age of 18."
- "Use of Google AI Studio and Gemini API is for developers building with Google AI models for professional or business purposes, not for consumer use."

Google Cloud route (Vertex / Gemini Enterprise Agent Platform), Service Specific Terms 20(d), modified 20 Dec 2026 (VERIFIED):
- "Customer will not, and will not allow End Users to, use a Generative AI Service as part of a website, Customer Application, or other online service that is directed towards or is likely to be accessed by individuals under the age of 18."

What this means (UNVERIFIED legal reading; get it checked):
- A 17-year-old may not create or use a Gemini key. A parent's key inside this app does not cure the "API Clients" sentence.
- A Class 12 JEE product is very likely "accessed by individuals under the age of 18". An age checkbox is unlikely to change that.
- DECISION NEEDED from the user before shipping or selling with Gemini. For under-18 use, the compliant cloud options found are Anthropic or OpenAI with minor safeguards (section 2).
- The technical notes below apply wherever Gemini use is permitted (adult user, adult-only product, or written permission from Google).

## G1. Recommended model per task

| Task | Paid tier | Free tier (adult testing only) | thinking_level | Tools |
|---|---|---|---|---|
| Quick hint | gemini-3.5-flash-lite | same | low | none |
| Step-by-step solve | gemini-helium | gemini-helium | medium | code_execution when numeric |
| Hard JEE Advanced | gemini-4-neon; escalate to gemini-4-carbon | gemini-helium | high (Helium/Neon also allow xhigh) | code_execution |
| Research | gemini-helium | gemini-helium (no Search) | high | google_search + url_context |

Model IDs, tiers and levels VERIFIED. The task mapping is UNVERIFIED (vendor descriptions, not tested on JEE problems). Build a small answer-key benchmark before fixing it.

Free-tier fallback order for solving (order is UNVERIFIED advice): gemini-helium, gemini-4-hydrogen, gemini-3.8-flash, gemini-3.6-flash, gemini-3-flash-preview, gemini-3.5-flash-lite, gemini-3.1-flash-lite.
- Clamp thinking_level to what each model accepts (table G2). Unsupported values may fail (UNVERIFIED).
- 429 `rate_limit_exceeded`: back off, same model. 429 `quota_exceeded`: next model. 404 `model_not_found`: next model and refresh ListModels.

Monthly cost at 30 image doubts/day (900/month), about 93.6 INR/USD (third-party rate sites). All token volumes are assumptions, so totals are UNVERIFIED.

| Scenario (2,000 input tokens each) | USD | INR |
|---|---|---|
| Mix: 300 hints (Flash-Lite, 600 out) + 510 solves (Helium, 3k out) + 90 hard (Neon, 10k out) | 27.7 | 2,590 |
| All Flash-Lite, 2k out | 5.0 | 470 |
| All Helium, 3k out | 23.0 | 2,150 |
| Add 30 research questions (Helium, 20k in, 4k out, Search within free quota) | +1.8 | +170 |

GST or other tax may add about 18% (UNVERIFIED).

## G2. Current models

VERIFIED: "Every general-purpose Gemini model accepts text, images, audio, video, and PDFs." Prices are standard paid USD per 1M input/output tokens; output includes thinking.

| Model ID | Status | Free API tier | Paid in/out | thinking_level (default) | Claim |
|---|---|---|---|---|---|
| gemini-helium | stable, GA 18 Dec 2026 | yes | 1.50/7.50 | minimal, low, medium, high, xhigh (high) | VERIFIED |
| gemini-4-neon | stable | no | 3.00/15.00 | low, medium, high, xhigh (high) | VERIFIED |
| gemini-4-carbon | stable | no | 4.00/20.00 | low, medium, high (medium) | VERIFIED |
| gemini-4-hydrogen | stable, succeeded by Helium | yes | 1.50/7.50 | low, medium, high, xhigh (high) | VERIFIED |
| gemini-3.8-flash | stable | yes | 1.50/7.50 from 1 Jan 2027 (0.75/3.75 until then) | low, medium, high (medium) | VERIFIED |
| gemini-3.6-flash | stable | yes | same as 3.8 | minimal, low, medium, high (medium) | VERIFIED |
| gemini-3.5-flash-lite | stable | yes | 0.30/2.50 | minimal, low, medium, high (minimal) | VERIFIED |
| gemini-3.1-flash-lite | stable, shuts down 7 May 2027 | yes | 0.25/1.50 | minimal, low, medium, high (minimal) | VERIFIED |
| gemini-3.1-pro-preview | preview | no | 2/12 (4/18 above 200k) | low, medium, high (high) | VERIFIED |
| gemini-3-flash-preview | preview | yes | 0.50/3.00 | minimal, low, medium, high (high) | VERIFIED |
| gemini-2.5-flash-lite | only for past users of 2.5 | yes | 0.10/0.40 | legacy thinkingBudget | VERIFIED |

Rate limits:
- VERIFIED: per-model free-tier RPM/TPM/RPD for these models are NOT published. The docs say to view them in AI Studio. Do not hard-code numbers.
- VERIFIED: limits are per project, not per key; RPD resets at midnight Pacific.
- VERIFIED: paid Tier 1 usually needs a 5 USD prepay, with a 10 USD per 10 minutes spend limit and a 250 USD billing cap.
- VERIFIED: some free projects need phone verification (403 `FREE_TIER_VERIFICATION_REQUIRED`).

## G3. Which API: Interactions (generateContent is legacy)

- VERIFIED: Interactions API is GA since June 2026 and "the recommended interface for all new projects". `generateContent` "is considered legacy" but "remains fully supported". Build on Interactions.
- VERIFIED: `POST https://generativelanguage.googleapis.com/v1beta/interactions`, header `x-goog-api-key`. Doc examples also send `Api-Revision: 2026-05-20`.
- VERIFIED: `store` defaults to true (retention: paid 55 days, free 1 day). Send `store:false` for student privacy and keep history locally.
- VERIFIED: `system_instruction`, `tools`, `generation_config` are not carried between turns. Send them every time.
- VERIFIED: Gemini 3.5+ and Gemini 4 ignore `temperature` and `top_p`; do not send sampling parameters.

Request (VERIFIED fields):
```json
{"model":"gemini-helium","store":false,"stream":true,
 "system_instruction":"You are a JEE tutor. Give a hint before the solution.",
 "input":[{"type":"user_input","content":[
   {"type":"text","text":"Solve this."},
   {"type":"image","mime_type":"image/png","data":"<BASE64>","resolution":"high"}]}],
 "generation_config":{"thinking_level":"medium","thinking_summaries":"auto","max_output_tokens":32000},
 "tools":[{"type":"code_execution"}]}
```
Non-stream response (VERIFIED shape):
```json
{"id":"v1_...","object":"interaction","model":"gemini-helium","status":"completed",
 "steps":[{"type":"thought","signature":"...","summary":[{"type":"text","text":"..."}]},
          {"type":"model_output","content":[{"type":"text","text":"..."}]}],
 "usage":{"total_input_tokens":1180,"total_output_tokens":90,"total_thought_tokens":245,
          "total_cached_tokens":0,"total_tool_use_tokens":0,"total_tokens":1515}}
```
- VERIFIED: billed output = `total_output_tokens` + `total_thought_tokens`.
- VERIFIED: `status` values: in_progress, requires_action, completed, failed, cancelled, incomplete, requires_continuation.
- VERIFIED: `max_output_tokens` includes thought tokens; too small a value returns empty or truncated text that is still billed.

SSE with `"stream":true` (VERIFIED):
```
event: interaction.created
data: {"interaction":{"id":"v1_...","status":"in_progress","object":"interaction","model":"gemini-helium"},"event_type":"interaction.created"}

event: step.start
data: {"index":0,"step":{"type":"thought"},"event_type":"step.start"}

event: step.delta
data: {"index":0,"delta":{"signature":"...","type":"thought_signature"},"event_type":"step.delta"}

event: step.stop
data: {"index":0,"event_type":"step.stop"}

event: step.start
data: {"index":1,"step":{"type":"model_output"},"event_type":"step.start"}

event: step.delta
data: {"index":1,"delta":{"type":"text","text":"Start with..."},"event_type":"step.delta"}

event: interaction.completed
data: {"interaction":{"id":"v1_...","status":"completed","usage":{"total_input_tokens":11,"total_output_tokens":90,"total_thought_tokens":245,"total_tokens":346}},"event_type":"interaction.completed"}

event: done
data: [DONE]
```
Also VERIFIED: `interaction.status_update`; delta types `thought_summary` (`content.text`), `arguments_delta`, `text_annotation_delta` (`annotations`); and `event: error` with `{"error":{"code":"...","message":"..."},"event_type":"error"}`.

Legacy `generateContent` (VERIFIED), only if needed: `POST /v1beta/models/{model}:generateContent`, or `:streamGenerateContent?alt=sse` (each `data:` line is a whole response chunk).
```json
{"systemInstruction":{"parts":[{"text":"..."}]},
 "contents":[{"role":"user","parts":[{"inline_data":{"mime_type":"image/png","data":"<BASE64>"}},{"text":"Solve."}]}],
 "generationConfig":{"thinkingConfig":{"thinkingLevel":"medium","includeThoughts":true}}}
```
Response: `candidates[].content.parts[]`, `candidates[].finishReason`, `usageMetadata{promptTokenCount,candidatesTokenCount,thoughtsTokenCount,totalTokenCount}`.

## G4. Thinking and signatures (VERIFIED)

- Gemini 3 and 4: use `thinking_level` (legacy API: `thinkingLevel`). Per-model values are in G2.
- Gemini 2.5: no thinkingLevel; use `thinkingBudget` (0 off, -1 dynamic).
- Gemini 4: `thinkingBudget` is deprecated; sent alone it maps to a level with a warning; with `thinkingLevel` it is a 400.
- Interactions: thoughts are separate `thought` steps with a required `signature` and optional `summary` (ask with `thinking_summaries:"auto"`). A summary may be absent.
- With `store:false`, turn 2 `input` = first user_input step + every model step unchanged (thought, tool call, tool result, output) + new user_input. "You MUST always resend all thought blocks exactly as they were received", even after switching model.
- When streaming, rebuild those steps from the deltas, keeping signatures byte-for-byte (the rebuild is UNVERIFIED; test it, or use non-stream for tool turns).
- Legacy API: thought parts have `thought:true`; signatures sit on parts as `thoughtSignature`. Return them exactly; omitting one during function calling on Gemini 3/4 is a 400.

## G5. Built-in tools

Request: `"tools":[{"type":"google_search"},{"type":"url_context"}]` (also `{"type":"code_execution"}`). VERIFIED.

Google Search (VERIFIED):
- Steps: `google_search_call.arguments.queries`, `google_search_result.result[].search_suggestions` (HTML+CSS), and `model_output.content[].annotations[]` `{type:"url_citation",url,title,start_index,end_index}`.
- Citation indices are measured in BYTES: slice the UTF-8 bytes, not the Python str.
- Legacy API `groundingMetadata`: `webSearchQueries`, `searchEntryPoint.renderedContent`, `groundingChunks[].web{uri,title}`, `groundingSupports[]{segment{startIndex,endIndex,text},groundingChunkIndices}`.
- Display duty: "will only display the Grounded Results with the associated Search Suggestion(s) to the end user who submitted the prompt", and not modify or intersperse them. No caching, analysis or click tracking; chat-history storage up to 2 years is allowed. Google stores prompts and output 30 days. So the UI must render the suggestion HTML (Qt WebEngine: UNVERIFIED design note).
- Quota: NOT available on the free API tier for Gemini 3/4 (AI Studio testing only). Paid: 5,000 queries/month free, shared, then 14 USD per 1,000; one request can run several queries; default cap 1,500 grounded requests/day. Only 2.5 has free API grounding (500 RPD), and new users cannot get 2.5.

Code execution (VERIFIED): Python only, 30 s limit, matplotlib for plots; no extra fee, tokens billed (re-read output counts as input). With images (zoom, crop, annotate) on Gemini 3 Flash and later, with thinking on. Steps: `code_execution_call{id,arguments.code}`, `code_execution_result{call_id,result}`.

URL context (VERIFIED): up to 20 URLs, 34 MB each; no paywalled or login pages, no YouTube; billed as input tokens; check `url_context_result` status.

Combining: Search + URL context VERIFIED. Search + code execution VERIFIED. Built-ins + your own functions is preview on Gemini 3/4 VERIFIED. Code execution + URL context, or all three, UNVERIFIED.

## G6. Images and PDF (VERIFIED)

- Image MIME types: PNG, JPEG, WEBP, HEIC, HEIF. Up to 3,600 image files per request.
- Inline size: the image guide says 20 MB total request; another page says 100 MB (50 MB PDF). Use 20 MB; downscale screenshots.
- Files API: 2 GB per file, 20 GB per project, deleted after 48 h; reference with `"uri"` in place of `"data"`.
- PDF, native: `{"type":"document","mime_type":"application/pdf","data":"<BASE64>"}`; 50 MB and 1,000 pages max, inline or uploaded.
- `resolution` per item (`low`, `medium`, `high`, `ultra_high` images only). Image tokens on Gemini 3/4: 280, 560, 1120, 2240; default 1120.
- PDF tokens per page: about 280, 560 (default), 1120.
- Carbon, Neon and Hydrogen also bill extracted PDF text by default. To send page images only, or a page range: `"processing":{"type":"static","page_options":{"start_page":3,"end_page":7,"content_layers":["page_image"]}}`.

## G7. Errors

Interactions documented shape (VERIFIED): `{"error":{"code":"model_not_found","message":"..."}}`

| HTTP | code | Action |
|---|---|---|
| 400 | invalid_request, parameter_unknown, failed_precondition | fix request or billing |
| 401 / 403 | authentication / permission_denied | key, verification |
| 402 | payment_required | prepay empty; do not retry |
| 404 | model_not_found, not_found | fall back |
| 429 | rate_limit_exceeded, too_many_requests / quota_exceeded (daily) | back off / switch model |
| 500, 503, 504 | api_error, service_unavailable, deadline_exceeded | retry with backoff |

Probe (VERIFIED): an invalid key on `/v1beta/interactions` actually returned HTTP 400, wrapped in an ARRAY, in the legacy shape. Parse both:
```json
[{"error":{"code":400,"message":"API key not valid. Please pass a valid API key.","status":"INVALID_ARGUMENT",
  "details":[{"@type":"type.googleapis.com/google.rpc.ErrorInfo","reason":"API_KEY_INVALID","domain":"googleapis.com"}]}}]
```
Legacy 429 is `status:"RESOURCE_EXHAUSTED"`, legacy 404 is `NOT_FOUND` (VERIFIED). `details[]` may carry these standard google.rpc entries; field names VERIFIED from the proto, but that Gemini sends them is UNVERIFIED (absent from current docs):
```json
{"@type":"type.googleapis.com/google.rpc.RetryInfo","retryDelay":"30s"}
{"@type":"type.googleapis.com/google.rpc.QuotaFailure","violations":[{"quotaMetric":"...","quotaId":"...","quotaDimensions":{},"quotaValue":"..."}]}
```
Use `retryDelay` or `Retry-After` when present, else exponential backoff.

## G8. ListModels (VERIFIED)

`GET https://generativelanguage.googleapis.com/v1beta/models?pageSize=1000` returns `models[]` and `nextPageToken`. Fields: `name`, `baseModelId`, `version`, `displayName`, `description`, `inputTokenLimit`, `outputTokenLimit`, `supportedGenerationMethods`, `temperature`, `maxTemperature`, `topP`, `topK`, `thinking`.
No vision, PDF, free-tier or thinking-level field. Ship a static capability table (G2) and intersect it with this list.

## G9. Terms and data (VERIFIED, exact quotes; age sentences are in G0)

- Free: "Google uses the content you submit to the Services and any generated responses to provide, improve, and develop Google products and services and machine learning technologies"; "human reviewers may read, annotate, and process your API input and output"; "Do not submit sensitive, confidential, or personal information to the Unpaid Services."
- Paid: "Google doesn't use your prompts (including associated system instructions, cached content, and files such as images, videos, or documents) or responses to improve our products". Prompts are logged for a limited period for abuse detection.
- "Paid" means the API is called through a project with active billing.
- India is listed under "Available regions". The terms say: "You may only access the Services (or make API Clients available to users) within an available region."

# 2. OTHER PROVIDERS (brief)

## 2.1 Models, price, access

| Provider | Quick / hard / max (USD in/out per 1M) | Free | Age and data | Claim |
|---|---|---|---|---|
| Anthropic | claude-haiku-5-5 (0.10/0.50, prompts up to 100k) / claude-sonnet-5-6 (2/10) / claude-opus-5-6 (4/20) | none; 5 USD minimum | claude.ai 18+. API may power products for minors with safeguards. "may not train models on Customer Content" | VERIFIED |
| OpenAI | gpt-6-luna (0.10/0.50) / gpt-6.2-sol (2/10) / gpt-6.3-astra (8/40) | these are not on the free tier; 5 USD | minors need parental consent plus safeguards; no training by default; abuse logs 30 days | VERIFIED |
| OpenRouter | resells the above | `:free` models | "at least 18 years of age"; some upstream providers train | VERIFIED |
| Ollama | local models; cloud pay-per-token | local is free | "at least 18 years old to use our services"; no training on cloud data | VERIFIED |

- Anthropic API terms: "Services under these Terms are not for consumer use", so the account holder should be the business or an adult, not the student (reading UNVERIFIED). Minor safeguards: age checks, moderation, reporting, AI disclosure, Anthropic's child-safety prompt if provided. (VERIFIED)
- Anthropic retention: privacy article says delete within 30 days; developer docs say not retained by default except "Covered Models" (includes Opus 5.6). (VERIFIED, pages differ)
- OpenAI requires zero data retention before processing data of children under 13 "or the applicable age of digital consent" (VERIFIED). India's DPDP Act treats under-18s as children needing verifiable parental consent, with duties phasing in around May 2027 (UNVERIFIED, secondary sources).
- OpenRouter free vision IDs: google/gemma-4-31b-it:free, google/gemma-4-26b-a4b-it:free, nvidia/nemotron-3.5-super-vl:free, nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free, particle-ai/particle-1:free. Limits 20/min and 50/day (1,000/day after buying 10 credits). (VERIFIED)
- Local Ollama: qwen3.5:2b (2.7-3.1 GB, Apache-2.0 on its Hugging Face card) is the realistic size for 7.5 GB RAM (VERIFIED sizes). Expect slow and weak JEE answers (UNVERIFIED). Ollama code is MIT; whether its service terms bind local use is UNVERIFIED.
- "Try today": no free cloud tier found that a 17-year-old may sign up for (UNVERIFIED as a universal claim). An adult-held or business-held Anthropic or OpenAI account with 5 USD covers thousands of quick doubts (estimate).
- Suggested defaults if the user is under 18 (UNVERIFIED judgment): Anthropic claude-haiku-5-5 for quick doubts, claude-sonnet-5-6 for solving and research (web search costs 10 USD per 1,000), claude-opus-5-6 for the hardest problems.
- Same 900-doubt mix: Anthropic about 36 USD / 3,390 INR (Haiku, Sonnet, Opus); OpenAI about 55 USD / 5,140 INR (Luna, Sol, Astra). All quick-model at 2k out: about 101 INR. (UNVERIFIED estimates)

## 2.2 Image limits and vision detection (VERIFIED unless tagged)

- Anthropic: JPEG/PNG/GIF/WebP, 10 MB base64, 8000x8000 px; 28 px patches (1000x1000 = 1,296 tokens). `GET /v1/models` gives `data[].capabilities.image_input.supported`.
- OpenAI: PNG/JPEG/WEBP/GIF, 512 MB request, 1,500 images. `GET /v1/models` has no capability field; keep a static table.
- OpenRouter: PNG/JPEG/WEBP/GIF. `GET https://openrouter.ai/api/v1/models`, check `architecture.input_modalities` contains `"image"`.
- Ollama: `GET /api/tags`, then `POST /api/show {"model":"..."}` and check `capabilities` contains `"vision"`.

## 2.3 Anthropic Messages (VERIFIED)

`POST https://api.anthropic.com/v1/messages`, headers `x-api-key`, `anthropic-version: 2026-10-21`. That version rejects `temperature`, `top_p`, `top_k` with 400.
```json
{"model":"claude-sonnet-5-6","max_tokens":16000,"stream":true,"system":"You are a JEE tutor.","output_config":{"effort":"medium"},
 "messages":[{"role":"user","content":[
  {"type":"image","source":{"type":"base64","media_type":"image/png","data":"<BASE64>"}},{"type":"text","text":"Solve."}]}]}
```
Non-stream: `{"id":"msg_...","type":"message","role":"assistant","content":[{"type":"text","text":"..."}],"model":"...","stop_reason":"end_turn","usage":{"input_tokens":2095,"output_tokens":503}}`
SSE `data:` objects, each preceded by `event: <type>`:
```
{"type":"message_start","message":{"id":"msg_...","content":[],"usage":{"input_tokens":25,"output_tokens":1}}}
{"type":"content_block_start","index":0,"content_block":{"type":"text","text":""}}
{"type":"content_block_delta","index":0,"delta":{"type":"text_delta","text":"Hello"}}
{"type":"content_block_stop","index":0}
{"type":"message_delta","delta":{"stop_reason":"end_turn","stop_sequence":null},"usage":{"output_tokens":15}}
{"type":"message_stop"}
```
`ping` and `error` events also occur; `message_delta` usage is cumulative. Thinking blocks can precede text, so select by block type, not index 0.
Error (probe): `{"type":"error","error":{"type":"authentication_error","message":"invalid x-api-key"},"request_id":"req_..."}`

## 2.4 OpenAI-compatible (OpenAI, OpenRouter, Ollama /v1) (VERIFIED)

`POST {base}/chat/completions`, `Authorization: Bearer KEY`. Bases: `https://api.openai.com/v1`, `https://openrouter.ai/api/v1`, `http://localhost:11434/v1`.
```json
{"model":"gpt-6.2-sol","stream":true,"stream_options":{"include_usage":true},"max_completion_tokens":16000,"reasoning_effort":"medium",
 "messages":[{"role":"system","content":"You are a JEE tutor."},{"role":"user","content":[
  {"type":"text","text":"Solve."},{"type":"image_url","image_url":{"url":"data:image/png;base64,<BASE64>"}}]}]}
```
Non-stream: `{"choices":[{"index":0,"message":{"role":"assistant","content":"..."},"finish_reason":"stop"}],"usage":{"prompt_tokens":1117,"completion_tokens":46,"total_tokens":1163,"completion_tokens_details":{"reasoning_tokens":0}}}`
```
data: {"object":"chat.completion.chunk","choices":[{"index":0,"delta":{"content":"Hello"},"finish_reason":null}]}
data: {"object":"chat.completion.chunk","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}
data: {"object":"chat.completion.chunk","choices":[],"usage":{"prompt_tokens":1117,"completion_tokens":46,"total_tokens":1163}}
data: [DONE]
```
- OpenRouter: sends `: OPENROUTER PROCESSING` comment lines; usage is always included, and its usage chunk has one empty-delta choice. Errors can appear mid-stream under HTTP 200.
- Errors (probe): OpenAI `{"error":{"message":"Incorrect API key provided: ...","type":"invalid_request_error","param":null,"code":"invalid_api_key"}}`; OpenRouter `{"error":{"message":"Missing Authentication header","code":401}}`.
Ollama native `POST http://localhost:11434/api/chat`:
```json
{"model":"qwen3.5:2b","stream":true,"messages":[{"role":"system","content":"You are a JEE tutor."},{"role":"user","content":"Solve.","images":["<BASE64>"]}]}
```
The stream is NDJSON, not SSE: `{"model":"...","message":{"role":"assistant","content":"Hello"},"done":false}` lines, then a `done:true` line with `prompt_eval_count`, `eval_count`. Errors are `{"error":"..."}`, also mid-stream; a stream without `done:true` is incomplete.

# 3. Open items

1. User's age and who the end users are: this decides whether Gemini may be used at all (G0).
2. Real free-tier limits: read them in AI Studio (adult account).
3. Run the examples with real keys, especially stateless signature replay and the 429 body.

## Sources (official unless noted)
- Gemini docs, base https://ai.google.dev/gemini-api/docs/ (also served at https://aistudio.google.com/docs/): terms, pricing, models, choosing-a-model, deprecations, changelog, rate-limits, billing, verification, available-regions, interactions-overview, get-started, streaming, thinking, thought-signatures, google-search, code-execution, url-context, tool-combination, image-understanding, document-processing, media-resolution, files, file-input-methods, api-errors
- https://aistudio.google.com/api-reference/interactions-api/create-interaction and /api-reference/models/list-models
- https://cloud.google.com/terms/service-terms ; https://github.com/googleapis/googleapis/blob/master/google/rpc/error_details.proto
- Anthropic: https://platform.claude.com/docs/en/ (models/overview, about-claude/pricing, build-with-claude/vision, build-with-claude/streaming, api/errors, api/versioning, api/models/list, manage-claude/api-and-data-retention); https://www.anthropic.com/legal/commercial-terms ; https://www.anthropic.com/legal/consumer-terms ; https://privacy.claude.com/en/articles/7996866 ; https://support.claude.com/en/articles/9307344
- OpenAI: https://developers.openai.com/api/docs/ (models, pricing, guides/images-vision, guides/your-data, guides/rate-limits, guides/safety-checks/under-18-api-guidance); https://developers.openai.com/api/reference/ ; https://openai.com/policies/services-agreement/
- OpenRouter: https://openrouter.ai/terms ; https://openrouter.ai/docs/api/reference/limits ; https://openrouter.ai/docs/api/reference/streaming ; https://openrouter.ai/api/v1/models
- Ollama: https://docs.ollama.com/api/chat ; https://docs.ollama.com/api/errors ; https://docs.ollama.com/api/openai-compatibility ; https://ollama.com/terms ; https://ollama.com/library/qwen3.5/tags ; https://huggingface.co/Qwen/Qwen3.5-2B
- Secondary: exchange-rate sites (e.g. https://tradingeconomics.com/india/currency); DPDP commentary https://takshashila.org.in/content/blogs/20251114-meity-notifies-dpdp-rules-2025.html
