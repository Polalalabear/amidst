# NL_QUERY_PARSE_V1: one-sentence query → tag panel (N1 Spotlight)

The N1 Spotlight parser lives in `src/amidst/q1q5/nl_query_parse.py` and serves `POST /api/nl_query_parse`.
The Workbench can submit the existing query form using that parse. The parse endpoint itself never executes a query.

## 1. Request

```json
{"session_ref": "…", "context": {"scene_id": "…", "run_ids": ["…"]}, "text": "追蹤紅衣的人 從西入口 0:10 到 0:30", "mode": "RULES"}
```

* `text`: non-empty after trimming, ≤ 200 characters. Anything else → `FORBIDDEN_INFERENCE_INPUT`.
* `mode`: `API` | `LOCAL` | `RULES` (default `RULES`). Same scope check as `q3_parse` (`session_ref`, scene, run).

* `accept_partial`: optional boolean, default false. Only submit true when the user has selected the available intersection.

## 2. Response (fixed shape)

```json
{"schema_version": "q-demo.nl-query-parse.v1",
 "action": "追蹤", "location": ["R1"], "target": ["person", "red"], "time": {"start": 10, "end": 30}, "unrecognized": [],
 "parser": "RULES", "latency_ms": 0.4, "cost_usd": 0.0,
 "fallback_trail": [{"parser": "RULES", "outcome": "OK", "latency_ms": 0.4}]}
```

| field | type | rule |
| --- | --- | --- |
| `action` | `"查找"` \| `"追蹤"` \| `null` | `null` when the sentence has no action cue. The UI then keeps the current mode; nothing is guessed. |
| `location` | `string[]` | canonical `region_ids` of the run, no duplicates |
| `target` | `string[]` | canonical class labels **or** colour labels of the run (`["person","red"]` = red clothing, person). No duplicates |
| `time` | `{start,end}` \| `null` | seconds of **elapsed source time** (numbers, `0 ≤ start < end`). `null` when no complete range was given. A single Spotlight wall-clock time selects up to one second within the recording |
| `unrecognized` | `string[]` | pieces of the sentence that matched nothing (≤ 16 items, each ≤ 64 chars). The UI marks them 「未辨識」. Never mapped to a nearest value |

Exactly these five keys; extra or missing keys fail validation. Metadata (`schema_version`, `parser`, `latency_ms`, `cost_usd`,
`fallback_trail`) is added by the server after validation.

## 3. Vocabulary source (not copied)

The closed vocabulary is the run's server catalog (`QRun.catalog`: `class_labels`, `color_labels`, `region_ids` and the
`*_aliases` tables), the same catalog the Q3 parser and the tag panel menus are built from. A value outside it is invalid for
every layer. Aliases (e.g. `西入口 → R1`, `紅 → red`, `人 → person`) are matched by the rules parser and are shown to the models in the
prompt; the models still must answer with canonical ids.

## 4. Parsers and fallback order

`mode=API`: API → LOCAL → RULES. `mode=LOCAL`: LOCAL → RULES. `mode=RULES`: RULES only (default; needs no key, no network).

* **API**: OpenAI chat completions with strict structured output (`json_schema`, vocabulary as `enum`s). Models `astra6`, `sol6.1`,
  `terra6.1` (`AMIDST_NL_OPENAI_MODEL`, default `astra6`). The key is read from `OPENAI_API_KEY` **on the server only**, at call time; it never
  appears in a response, a recording, a log or the front end. Uses the #526 transport/extraction helpers (`agent_providers`).
* **LOCAL**: Ollama on loopback (`AMIDST_NL_OLLAMA_MODEL`, `AMIDST_NL_OLLAMA_ENDPOINT`, default `http://127.0.0.1:11434`), JSON-schema `format`.
* **RULES**: `parse_rules` is a pure function with no I/O or model calls. The caller injects clock resolution as a callable.
* **Spotlight** interprets `HH:MM:SS` and Chinese AM/PM literals such as `下午一點` on the selected recording's date and timezone. Ranges accept `~`, `～` and `到`. It binds recognized wall times and explicit class/colour tags before applying model interpretations. `M:SS`, single-digit-hour `H:MM:SS` and duration units keep their elapsed meaning. One declared clock is required for wall time. Mixed formats, reversed ranges and midnight rollover are rejected. Standalone LIVE and WP5 callers keep elapsed parsing.
* A wholly uncovered interval returns HTTP 422 `OUT_OF_RANGE`. A partially covered interval returns HTTP 422 `TIME_SCOPE_PARTIAL`. The optional error `time_scope` contains `requested` and `available` ISO wall-time boundaries. The operator can explicitly retry the intersection using `accept_partial`.
* The recorded Demo binds `API` to the existing file-queue gateway when `AMIDST_RECORDED_NL_OPENAI=gpt-4o-mini` and the worker is started with `--nl-model gpt-4o-mini`. The worker owns the API key and spend ledger. The Demo audit hook stays in place.

A layer is skipped to the next one when: it is not configured (`NOT_CONFIGURED`), exceeds the timeout (`TIMEOUT`, default 2500 ms per
remote layer), fails (`UNAVAILABLE`), or returns something that does not pass §2 validation (`SCHEMA_REJECTED`). Validation is
applied to every model answer before it is returned; RULES output is validated too. `fallback_trail` lists every layer tried with its outcome.

## 5. Recorded fields

`parser` (`API`|`LOCAL`|`RULES`, the layer that produced the answer), `latency_ms` (wall time of the whole call, all layers),
`cost_usd` (sum over attempted layers. RULES and LOCAL are `0.0`. API uses the configured token prices and reported usage when available. An unavailable cost stays `null`, while the gateway ledger retains the guard charge). Optional `recorder` receives one row per remote call (request hash, parsed answer, model, usage, wall_ms); recording
failures never break a parse. Tests use fake clients or recordings; no real API is called in CI.

## 6. Front end

The Spotlight bar (⌘K / magnifier, centered, blurred backdrop, Esc closes) shows the parsed fields as chips while typing (debounced, RULES
locally via the same endpoint) and 「未辨識」 chips for `unrecognized`. Enter and result-row clicks validate the selected query before filling
the existing query window and submitting. Search supports a catalogued location and at most one class and one clothing colour. Clothing
colour applies to people. Tracking through Spotlight supports people and cannot keep a location constraint. Unrecognized terms, including
incomplete or reversed elapsed times, keep the original sentence open for editing and prevent submission.

Spotlight reports an uncovered interval separately from a completed search with zero matches. An explicit retry for partial coverage uses
the available intersection and still checks the other conditions before submitting. The final mode comes only from the admin setting
(`nlParser`: `RULES` (default) | `API` | `LOCAL`). Spotlight checks the rules result for the same sentence and recording before using an
optional model. A model answer must preserve the action, location, target and time from that result.

## Paid-API guard (shared spend guard)

`mode=API` is only a request. The paid layer runs only when the server opts in (`AMIDST_API_ENABLED=1`) **and** sets `AMIDST_API_MAX_USD_TOTAL` above 0 (default 0). Otherwise the layer reports `API_DISABLED` (or a cap reason: `PRICE_UNKNOWN`, `PER_CALL_TOKEN_CAP`, `PER_CALL_COST_CAP`, `RATE_LIMIT`, `DAILY_CALL_CAP`, `DAILY_COST_CAP`, `TOTAL_BUDGET`) as its `fallback_trail` outcome and the chain falls back to LOCAL, then RULES. The shared implementation is `src/amidst/q1q5/api_budget.py`. The ledger is `usage.jsonl` in `AMIDST_API_USAGE_DIR`. Use `scripts/api_budget_estimate.py` for the dry-run estimate.
