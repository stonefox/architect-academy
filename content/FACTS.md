# Verified fact base for question authoring

Checked against platform.claude.com and code.claude.com docs in December 2026. Write questions only from facts in this file, or check new ones first. Items marked (inferred) are not stated outright in the docs.

## Organisations, workspaces, keys, limits

- A workspace organises API usage within an organisation and separates projects, environments or teams "while maintaining centralized billing and administration". Every request runs in exactly one workspace.
- Every organisation has a default workspace that cannot be renamed, archived or deleted. Access to it follows each member's organisation role.
- The default maximum is 1,000 workspaces per organisation (archived workspaces and the default workspace don't count). Only organisation admins can create workspaces.
- Scoped per workspace: Developer API keys (workspace-scoped keys can only reach that workspace's resources), Files, Message Batches, Skills, and the prompt cache (on the Claude API, Claude Platform on AWS and Foundry; Bedrock and Google-managed Vertex isolate caches by organisation only).
- Each workspace can have custom **spend and rate limits**. "If not set, workspace limits match the organization's limit." Workspace limits cannot raise the organisation's limits.
- "Organization-wide limits always apply, even if workspace limits add up to more." The sum of workspace limits **may exceed** the org limit.
- A workspace at its own limit returns HTTP 400 `invalid_request_error`, "You have reached your specified workspace API usage limits".
- A spend limit on the default workspace might not stop all usage there; the org spend limit applies to all of it. Default-workspace spend limits are not available on Claude Platform on AWS or Google Cloud (Anthropic managed).
- Only the Claude Code workspace supports per-user monthly spend limits. The docs describe no per-key spend limit.
- (Dec 2026 docs: API keys are now **personal**, **service account** or **workspace (legacy)** keys; personal and service account keys can be scoped to one workspace or to the organisation, and organisation-scoped keys must send `anthropic-workspace-id`. See the verified section at the end.)
- Key types: **Developer API keys** call Claude. **Admin API keys** (`sk-ant-admin...`) manage and report on the organisation, and "An Admin API key can't call Claude." Only organisation admins can create Admin keys, and individual Console accounts can't. Workspace-scoped keys don't work on the Admin API.
- Organisation roles: user (playground), claude_code_user (playground and Claude Code), developer (manage API keys), billing (manage billing), admin (everything, plus manage users). Workspace roles: Workspace User, Limited Developer, Developer, Admin, Billing. Org admins automatically get Workspace Admin on every workspace. Org users and developers must be added to each workspace explicitly.
- Usage and Cost Analytics API (beta): `/v1/organizations/analytics/usage` and `/cost`, grouped by workspace, API key, model, service tier or identity (up to 5 dimensions). Data refreshes within about 4h, and up to 24h. The legacy Usage and Cost API attributes default-workspace usage to `workspace_id: null`.
- Monthly spend caps by tier: Start $500, Build $1,000, Scale $200,000, Custom none. At the cap, usage pauses until 00:00 UTC on the 1st of next month. Tiers advance automatically with usage history.
- Claude Platform on AWS: a request names its workspace in the `anthropic-workspace-id` header, and per-workspace rate limit configuration isn't available there. Google Cloud (Anthropic managed): the workspace is in the base URL.

## Rate limits

- RPM, ITPM and OTPM per model, by tier. On the Claude API, default ITPM counts only uncached input: `input_tokens` and `cache_creation_input_tokens` count, and `cache_read_input_tokens` does **not**.
- Batches have their own limits and don't affect Messages API limits. Token counting has separate RPM limits (Start 5,000, Build 10,000, Scale 20,000).

## Prompt caching

- The prefix order is tools → system → messages. A change invalidates its own level and every later level.
- Invalidation: tool definitions change everything; web search, citations or speed toggles change system and messages; tool_choice and images change messages only; thinking and effort parameters are model-specific.
- Up to 4 breakpoints. The lookback window is 20 blocks per breakpoint.
- `"cache_control": {"type": "ephemeral"}` gives 5 minutes, and `"ttl": "1h"` gives 1 hour. Writes cost 1.25× (5m) or 2× (1h). Reads cost 0.1× generally, 0.05× on Opus 5.5 and Sonnet 5.5, and 0.025× on Fable/Mythos 5.1–5.2. A hit refreshes a 5-minute entry. With mixed TTLs, 1h entries must come before 5m entries.
- Minimum cacheable length: 512 tokens (Opus 5.5, Sonnet 5.5, Haiku 5.5, Fable/Mythos 5.x, Opus 5), 1,024 (Opus 4.8, Sonnet 5, Sonnet 4.6, Opus 4.1/4, Sonnet 4), 2,048 (Opus 4.7), 4,096 (Opus 4.6/4.5, Haiku 4.5). Below the minimum there is no error and no caching.
- Usage: total input = `cache_read_input_tokens + cache_creation_input_tokens + input_tokens`. `input_tokens` covers only what comes after the last breakpoint.
- Different organisations never share caches. Workspaces are isolated on the Claude API, Claude Platform on AWS and Foundry.
- Batches: cache hits are best effort. Use identical cache_control blocks and consider the 1h TTL.

## Messages API tool use

- stop_reason values: end_turn, max_tokens, stop_sequence, tool_use, pause_turn (server-tool loop hit its iteration limit; send the content back unchanged as the assistant turn with the same tools and no new user message), refusal, model_context_window_exceeded.
- If max_tokens truncates a tool_use block, retry with a higher max_tokens.
- Tool results go in a **user** message immediately after the assistant tool_use turn (sent back unchanged), with one tool_result per tool_use matched by `tool_use_id`. tool_result blocks come **first** in the content array, and text before them is a 400. Text after them is allowed but causes empty end_turn responses ("Never add text blocks immediately after tool results").
- Parallel tool calls: all results go in ONE user message. A call you skip still gets a tool_result with `is_error: true`.
- `disable_parallel_tool_use` goes inside tool_choice. With auto it allows at most one tool; with any or tool, exactly one.
- tool_choice: auto (default with tools), any, tool (+name), none. With any/tool the response starts with the tool call, so there's no text before it. Manual extended thinking does not allow any/tool. **Opus 5.5, Sonnet 5.5, Fable/Mythos 5.1–5.2 reject any/tool with a 400**; use auto + `strict: true` + instruction.
- `strict: true` on a tool definition guarantees schema-valid inputs.
- Server tools (web search, web fetch, code execution) run on Anthropic's side. You don't send tool_result for them.
- Tool search tool: `tool_search_tool_regex_20251119` / `tool_search_tool_bm25_20251119`, with `defer_loading: true` per tool. Returns up to 5 tools per search by default. At least one tool must stay non-deferred. Keep the 3–5 most-used tools loaded. Use it when there are 10+ tools, over 10k tokens of definitions, or accuracy degrades above 30–50 tools. Max 10,000 deferred tools. A deferred tool can't carry cache_control. Not available in Managed Agents.

## Structured outputs and citations

- Structured outputs: `output_config.format = {"type": "json_schema", "schema": {...}}` (the older `output_format` is deprecated). Available on every model. Not supported: recursive schemas, oneOf (use anyOf), numeric min/max, string min/maxLength. `additionalProperties` must be false. Prefill is incompatible. Output may still fail to match on refusal or max_tokens.
- Citations: `"citations": {"enabled": true}` on a document block. Location types: char_location (plain text), page_location (PDF), content_block_location (custom content). `cited_text` does not count toward output tokens. **Citations + structured outputs = 400.** Compatible with caching, batches and token counting.

## PDFs, Files API, token counting

- PDFs: request size 128 MB on the Claude API (varies by platform). 600 pages (100 when the context window is under 1M). Each page is sent as an image plus extracted text, about 1,500–3,000 text tokens per page. Sources are URL, base64 or Files API `file_id`. Bedrock and Google-managed Vertex support **base64 only**. On Foundry, file_id needs a "Hosted on Anthropic" deployment.
- Files API: out of beta, no header needed. `POST /v1/files`, referenced as `{"type": "file", "file_id": ...}` in document or image blocks, or `container_upload` for code execution. 500 MB per file, 1 TB per organisation. **Scoped to the workspace**: any key with access to the workspace can read all its files. Never accept file_ids from end users. Files persist until deleted or until `expires_in_seconds` (1h–90d) passes. Only files created by skills or code execution can be downloaded. File operations are free, but **file content is billed as input tokens on every request that uses it**. Available on the Claude API, Claude Platform on AWS, Google Cloud (Anthropic managed) and Foundry (hosted on Anthropic). **Not ZDR-eligible.** Not HIPAA-eligible.
- Token counting: `POST /v1/messages/count_tokens`, free but rate limited, returns an estimate. Doesn't accept url or file sources (send base64). Claude 4.7+ tokenizer gives about 30% more tokens for the same text.

## Batches

- 50% off all usage. Up to 100,000 requests or 256 MB per batch. Most batches finish within 1h; they expire at 24h, and expired requests are not billed. Results are available for 29 days. `custom_id` must be unique, `^[a-zA-Z0-9_-]{1,64}$`. Results arrive in any order. Result types: succeeded, errored, canceled, expired. Scoped to the workspace. **Not ZDR-eligible.** Unsupported in a batch: stream, fast mode, fallbacks.

## Context management

- Context editing (beta, `context-management-2025-06-27`): `context_management.edits` with `clear_tool_uses_20250919` (trigger default 100k input tokens; keep 3 tool uses; `clear_at_least`; `exclude_tools`; `clear_tool_inputs` false) and `clear_thinking_20251015` (must be listed first). Runs server-side; the client keeps the full history. Cleared results become placeholders. **Invalidates the cache** from the cleared point. The response reports `applied_edits`.
- Server-side compaction: `compact_20260112` in `context_management`. It summarises the history and replaces it. Anthropic recommends it over SDK compaction.
- Memory tool `memory_20250818`: Claude gets a warning near the clearing threshold so it can save notes first.

## Claude Code

- Hook exit codes: 0 = success (JSON on stdout is parsed); 2 = blocking error (stderr goes to Claude); anything else = non-blocking, and the action proceeds unless the hook sets `"onFailure": "block"`. A PreToolUse hook that times out does not block by default.
- Exit 2 can't block PostToolUse (the tool already ran; stderr goes to Claude).
- PreToolUse JSON: `permissionDecision` allow / deny / ask / defer (defer needs -p). Precedence across hooks: deny > defer > ask > allow. **A hook "allow" doesn't override deny rules.** `updatedInput` replaces the whole input.
- Stop hook: `"decision": "block"` + reason, or exit 2. Check `stop_hook_active`. There is a cap of 8 consecutive continuations, which resets on each tool call.
- Matchers: plain strings match exactly (`Edit|Write` lists); anything else is an unanchored JS regex. MCP tools are `mcp__<server>__<tool>`, so `mcp__jira__.*` matches every tool on that server.
- Subagents: in `.claude/agents/` (project) or `~/.claude/agents/` (user). Required frontmatter is name and description. With **`tools` omitted, the subagent inherits every tool available to subagents, including MCP tools.** A non-fork subagent starts with fresh context: its prompt, CLAUDE.md, and the task message Claude writes. It can nest up to 3 levels by default.
- Headless: `claude -p`. `--output-format` text / json / stream-json. `--json-schema` together with json output puts the result in `structured_output`. `--allowedTools` / `--disallowedTools`. `--max-turns`. `--resume <session_id>` / `--continue`. `--append-system-prompt` adds to the default prompt; `--system-prompt` replaces it, losing tool guidance and safety.
- `--bare`: skips auto-discovery of hooks, skills, custom commands, subagents, MCP servers, auto memory and CLAUDE.md for faster startup. It keeps Bash, read and edit. It still reads settings files and their permission rules, but hooks and `.mcp.json` servers don't run. It **ignores claude.ai login, Console login and `CLAUDE_CODE_OAUTH_TOKEN`**, so it needs `ANTHROPIC_API_KEY` or an `apiKeyHelper`. Bedrock, Vertex and Foundry credentials still work. Recommended for CI and scripts, and planned to become the default for -p. Without --bare, -p runs a project's hooks and .mcp.json servers even in an untrusted folder.
- Permission modes: default (manual), acceptEdits, plan, auto (classifier), dontAsk (denies anything that would prompt; allowed tools still run), bypassPermissions.
- Permission rules: deny → ask → allow, first match wins, and allow can't carve exceptions out of deny. Bash `*` matches any text. Compound commands are split, and deny applies if any part matches. Bash rules aren't a security boundary (`/bin/rm`, `bash -c`), so use a sandbox (`sandbox.filesystem.denyWrite`; the sandbox is off by default and allows writes to the working directory by default).

## Residency, ZDR, Managed Agents, MCP connector, memory

- `inference_geo`: "global" (the default, standard price) or "us" (US-only infrastructure, **1.1×** on every token category, Claude 4.6+ only; older models return a 400 if it's sent). Works with Batches. Rate limits are shared across geos. Workspace settings: `allowed_inference_geos` (a disallowed geo returns 400) and `default_inference_geo` (the fallback when a request omits it). **Workspace geo** (data at rest, image transcoding, code execution) is set at workspace creation and can't be changed; "us" is currently the only option. Not applicable on Bedrock or Google-managed Vertex (the endpoint region decides). On Foundry, use the US Data Zone Standard deployment type instead.
- ZDR is enabled **per organisation** by contacting sales, and each new org needs it enabled separately. Under Legacy ZDR, prompts and responses aren't stored at rest after the response returns. **Not ZDR-eligible:** Batches (29-day retention), Files API, MCP connector, Agent Skills, Programmatic tool calling, Managed Agents (except self-hosted under Legacy ZDR), the code execution tool (container data kept up to 30 days), and newer web search/fetch dynamic filtering by default. Also not covered: the Console, consumer apps, Team/Enterprise interfaces, and third-party integrations. **Covered Models** (Fable 5/5.1/5.2, Mythos 5/5.1/5.2) need 30-day retention, and Legacy ZDR is unavailable for them unless Anthropic authorises it. Eligible: structured outputs (the schema is cached up to 24h), citations, PDFs, token counting, the memory tool and inference_geo.
- Managed Agents (beta, header `managed-agents-2026-04-01`): Agent (model, system prompt, tools, MCP servers, skills), Environment (Anthropic cloud sandbox or self-hosted; networking can be limited with allowed hosts), Session (`POST /v1/sessions` with agent and environment_id), and Events (SSE). Tools: `agent_toolset_20260401` (bash, file operations, web search and fetch) plus MCP, with credentials from a vault. Anthropic stores history, sandbox state and outputs server-side. Available on the Claude API, Bedrock, Claude Platform on AWS and Google Cloud (Anthropic managed); **not Foundry**. Not ZDR or HIPAA eligible. Best for long-running, asynchronous agents. A Messages API loop suits custom loops and fine-grained control. Files written to `/mnt/session/outputs/` can be downloaded via the Files API, and uploads are mounted read-only at `/mnt/session/uploads`.
- MCP connector (beta): `mcp_servers: [{type: "url", url: "https://...", name, authorization_token}]` plus `tools: [{type: "mcp_toolset", mcp_server_name}]`. Header `mcp-client-2025-11-20` (or the newer `mcp-client-2026-09-15` on the Claude API and Google Cloud Anthropic managed). The server must be **public HTTPS** (Streamable HTTP or SSE), and **local stdio servers can't connect**. You handle OAuth and refresh yourself. Tools only. Available on the Claude API, Claude Platform on AWS, Google Cloud (Anthropic managed) and Foundry. Not ZDR-eligible.
- Memory tool `memory_20250818`: **client-side**, so your app executes view, create, str_replace, insert, delete and rename under /memories, and storage is yours. Available on every model and platform. ZDR-eligible.
- Managed Agents **memory stores** (`client.beta.memory_stores`, beta `agent-memory-2026-07-22`) persist across sessions but are **hosted by Anthropic** as part of Managed Agents, so they don't meet a "stored only on our own systems" requirement. The memory tool is the client-side alternative.

## Structured outputs (more)

- Strict tool use and JSON outputs are separate and can be combined. Structured outputs aren't available in Managed Agents. Enum capitalisation isn't guaranteed.

## Deployment surfaces

| | Claude API | Claude Platform on AWS | Bedrock | Google Cloud (Anthropic managed) | Google Cloud (Google managed, "Vertex") | Microsoft Foundry |
|---|---|---|---|---|---|---|
| Operated by | Anthropic | **Anthropic** (inside AWS) | **AWS** | Anthropic | **Google** | Azure-hosted or "Hosted on Anthropic" deployments |
| Billing | Anthropic | AWS Marketplace (Claude Consumption Units) | AWS native | Google Cloud Marketplace | Google Cloud | Azure Marketplace (CCUs, no commitment) |
| Auth | Console API key | IAM SigV4 or a CP-on-AWS API key made in the AWS console (standard Console keys **don't work**); no OAuth | Bedrock service role, IAM role (12h) or bearer tokens; SigV4 on the legacy runtime | IAM roles claude.admin, claude.user, claude.viewer | Google ADC, roles/aiplatform.user | API key or **Entra ID** token (Entra required for Mythos) |
| Workspaces | Yes | Yes, bound to one AWS region, `anthropic-workspace-id` header, IAM-based membership | No | Yes, workspace ID in URL | No | No (resources and deployments) |
| Rate limits | Anthropic tiers | **Anthropic tiers** (new orgs start at Start) | **AWS quotas** (default 2M input TPM) | Anthropic | Google | Azure; no Anthropic rate-limit headers |
| Model IDs | claude-opus-5-5 | **Same as first-party** | anthropic.claude-opus-5-5 with a global./us./eu./jp./au. prefix on runtime; a bare ID fails in most regions | Same | claude-opus-5-5 (older: @date) | **Deployment name** |
| Residency | inference_geo global/us (+10%), workspace geo | inference_geo global/us (1.1×); region doesn't pin inference | Regional endpoints / CRIS (eu. etc.) for residency, +10% over global on 4.5+ | Global only | Global, multi-region **us or eu**, or regional (regional only up to Sonnet 4.6), +10% for regional or multi-region | Global Standard or **US Data Zone**; Hosted on Anthropic is Global only; no EU |
| New models | Day one | Typically same day | Bedrock release schedule, varies by region | | Lifecycle dates may differ | Follows Claude API lifecycle |
| ZDR | Per org, via sales | On request | AWS governs data handling | Same as API | Google governs | Azure-hosted stores retained content on Azure |

Feature gaps (docs lists):
- **Claude Platform on AWS**: "full feature parity with the first-party Claude API" apart from fast mode, OpenAI-compatible endpoints, OAuth, the Claude Code Analytics API and parts of the Admin API. It has Files, Batches, code execution, Skills, all caching (5m, 1h, automatic), Managed Agents, and an MCP connector for public servers.
- **Bedrock**: no Files API or URL sources, no Message Batches API, no code execution, no web fetch, no Agent Skills, no MCP connector, no Admin/Usage/Compliance APIs. The legacy runtime also lacks web search and automatic caching (use explicit breakpoints). Citations, structured outputs and caching work. Managed Agents is available on Bedrock with its own client. Fable 5.2 and Mythos 5.2 aren't on Bedrock (mantle).
- **Google managed (Vertex)**: no Files or URL sources, code execution, web fetch, Skills, MCP connector, Message Batches API, Admin/Usage APIs or Managed Agents. Web search, citations, structured outputs and caching work. PDFs are base64 only.
- **Foundry**: on any hosting, no Admin API, Managed Agents, Compliance API, Models API or Message Batches API. Azure-hosted also lacks code execution, Skills, programmatic tool calling and the Files API, and has basic web search/fetch versions only.
- Cache isolation: workspace-level on the Claude API, CP on AWS and Foundry; organisation-level on Bedrock and Google managed.

## Prompt caching in detail (verified against live docs, Dec 2026)


PC = https://platform.claude.com/docs/en/build-with-claude/prompt-caching
RL = https://platform.claude.com/docs/en/api/rate-limits
TU = https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-use-with-prompt-caching
CD = https://platform.claude.com/docs/en/build-with-claude/cache-diagnostics
BP = https://platform.claude.com/docs/en/build-with-claude/batch-processing
MS = https://platform.claude.com/docs/en/build-with-claude/mid-conversation-system-messages

## Mechanics
- Prefix covers `tools`, `system`, `messages` "in that order", up to and including the block with `cache_control`. Changes at each level invalidate that level and all subsequent levels. (PC)
- "Cache writes occur only at your breakpoint": a marked block writes exactly one entry, a cumulative hash of the prefix ending there; no entries are written for earlier positions. (PC)
- Reads: the system checks the hash at the breakpoint, then walks backward one block at a time looking for entries that PRIOR requests wrote. "It is looking for prior writes, not for stable content." (PC)
- Lookback window: at most 20 positions per breakpoint, counting the breakpoint itself as the first. If nothing matches, checking stops (or resumes from the next explicit breakpoint). On the Claude API a run of consecutive `tool_use` blocks counts as one position, and so does a run of consecutive `tool_result` blocks. (PC)
- Doc worked example: turn 2 breakpoint at block 15 hits turn-1 entry at block 10; turn 3 breakpoint at block 35 checks 35..16 and misses the block-15 entry; a second breakpoint at block 15 "starts a second lookback window there". (PC)
- Common mistake: breakpoint on a block containing a timestamp / per-request content -> fresh write every request, never a read; lookback does not find the stable blocks behind it because nothing was written there. Fix: put `cache_control` on the last block that stays identical. Automatic caching has the same problem in that structure. (PC)
- Max 4 breakpoints per request. Use multiple when sections change at different frequencies (e.g. tools rarely, context daily), for control over what's cached, or when a growing conversation pushes the breakpoint 20+ blocks past the last write ("Add a second breakpoint closer to that position from the start so a write accumulates there before you need it"). (PC)
- Breakpoints themselves cost nothing; number of breakpoints doesn't affect price. (PC FAQ)
- A cache entry only becomes available after the first response starts; for parallel requests wait for the first response. (PC)
- `ephemeral` is the only cache type. No way to manually clear the cache. (PC)
- Cacheable: tool definitions, system blocks, text in user and assistant turns, images/documents in user turns, tool_use and tool_result blocks. Not directly cacheable: thinking blocks (cached alongside other content in prior assistant turns, and count as input tokens when read), sub-content blocks such as citations (cache the document instead), empty text blocks. (PC)
- Tools: put `cache_control` on the last tool; for `mcp_toolset` (and computer/browser use toolsets) put it on the toolset entry. Deferred tools (`defer_loading`) aren't in the prefix; discovered tools are appended as `tool_reference` blocks, preserving the cache. (TU)

## Automatic caching
- Top-level `cache_control` field on the request body; the system applies the breakpoint to the last cacheable block and moves it forward as the conversation grows. Default 5m; `"ttl": "1h"` allowed. (PC)
- Uses one of the 4 slots when combined with explicit breakpoints. Edge cases: last block already has explicit marker with same TTL -> no-op; different TTL -> 400; 4 explicit breakpoints already -> 400; last block not eligible -> silently walks backward to nearest eligible block, else skips caching. (PC)
- Same pricing, minimums, ordering and 20-block lookback as explicit. (PC)
- Available on every platform except Amazon Bedrock (`bedrock-runtime`), where a top-level `cache_control` returns 400. (PC)
- Best practice: start with automatic caching for multi-turn; use explicit block-level breakpoints for sections with different change frequencies. (PC)
- Pre-warming (`max_tokens: 0`) must use an explicit breakpoint on the last shared block, not automatic caching (which would key to the placeholder). Rejected with `stream: true`, `thinking.type: "enabled"`, `output_config.format`, forced `tool_choice` (tool/any), and inside Message Batches. (PC)

## TTL and pricing
- Default 5 min; "refreshed for no additional cost each time the cached content is used". Lifetime measured from the START of the request that writes or reads the entry; generation time counts against it. (PC)
- `"cache_control": {"type": "ephemeral", "ttl": "1h"}`. 1h available on every platform that supports prompt caching. (PC)
- Multipliers: 5m write 1.25x base input; 1h write 2x; reads 0.1x, except 0.05x on Opus 5.5 and Sonnet 5.5, and 0.025x on Fable 5.2/Mythos 5.2/Fable 5.1/Mythos 5.1 (Fable 5 / Mythos 5 are 0.1x: $1 on $10). Multipliers stack with the Batch discount, long-context pricing and data residency. (PC)
- e.g. Opus 5.5: $4 base, $5 5m write, $8 1h write, $0.20 read. Haiku 4.5: $1 / $1.25 / $2 / $0.10. Sonnet 4.6: $3 / $3.75 / $6 / $0.30. (PC)
- Use 5m if the prompt is reused more often than every 5 minutes (keeps refreshing free). 1h for gaps 5-60 min, side-agents over 5 min, users who may reply after 5 min, and rate-limit utilisation. Same latency for 5m and 1h. (PC)
- Mixing TTLs: longer TTL entries must appear before shorter ones. Billing positions A (last hit), B (last 1h block after A), C (last block): read A, 1h write (B-A), 5m write (C-B). A read of a 5m entry restarts its 5m lifetime even if the request now sets 1h. (PC)
- `usage.cache_creation` splits writes into `ephemeral_5m_input_tokens` and `ephemeral_1h_input_tokens`; `cache_creation_input_tokens` equals their sum. (PC)
- Server tools (web search, web fetch, code execution): when the request has at least one `cache_control`, the API auto-places a breakpoint on the server tool result, always 5m TTL, so 5m writes appear even if all your markers are 1h. (TU)

## Minimum cacheable length (Claude API, Claude Platform on AWS, Google Cloud (Google managed), Foundry)
- 512: Fable 5.2, Mythos 5.2, Fable 5.1, Mythos 5.1, Opus 5.5, Opus 5, Sonnet 5.5, Fable 5, Mythos 5, Haiku 5.5. (PC)
- 1,024: Opus 4.8, Sonnet 5, Sonnet 4.6, Opus 4.1, Opus 4, Sonnet 4. (PC)
- 2,048: Mythos Preview, Opus 4.7. (PC)
- 4,096: Opus 4.6, Opus 4.5, Haiku 4.5. (PC)
- Shorter prompts are processed without caching, no error; both `cache_creation_input_tokens` and `cache_read_input_tokens` are 0. (PC)
- Amazon Bedrock (`bedrock-mantle`): see AWS's Bedrock prompt caching docs for per-model minimums, failure behaviour and usage-field names. (PC)

## Invalidation (PC table; TU table)
- Tool definitions (names, descriptions, parameters): invalidates tools, system and messages caches.
- Web search toggle, citations toggle, `speed` (fast vs standard): tools cache valid; system and messages invalidated. Web fetch toggle same (TU).
- `tool_choice`, images added/removed anywhere: only messages cache invalidated. `disable_parallel_tool_use` change: messages cache (TU).
- Thinking parameters (mode; `budget_tokens` in extended mode): messages always invalidated; tools/system "model-specific" (invalidated on models that render the configuration ahead of them).
- `output_config.effort`: can invalidate messages, and on some models tools/system; setting effort explicitly to the model's default equals omitting it (no invalidation). Effort in a `role: "system"` message inside `messages` keeps the prefix (models with per-message effort).
- Non-tool-result user content with thinking: on Opus 4.5+ Opus, Sonnet 4.6+ Sonnet, Haiku 5.5, every Fable/Mythos model, thinking blocks are preserved -> cache valid. On other models previous thinking blocks are stripped and messages after them drop out of cache. Tool-result-only user messages keep the cache valid on all models.
- Dropped thinking blocks: messages cache invalidated from that block onward.
- Mid-conversation system messages: append `{"role": "system"}` to `messages` instead of editing top-level `system`; cached prefix stays. Available on Fable 5.2/5.1/5, Mythos 5.2/5.1/5, Opus 5.5, Opus 5, Opus 4.8, Sonnet 5.5, Haiku 5.5; NOT Sonnet 5. Status stable, no beta header. (PC, MS)
- Mid-conversation tool changes: `tool_addition` / `tool_removal` blocks in a system message, `tools` unchanged, beta headers `inline-tools-2026-09-15` (Claude API, CP on AWS, Google Cloud Anthropic-managed, Foundry; also defines tools inline) or `mid-conversation-tool-changes-2026-07-01` (also Google managed and Bedrock; references only). (MS)
- Troubleshooting list: identical sections and marker locations; within TTL; consistent `tool_choice`, images, thinking, effort; minimum length; breakpoint on a stable block; stable key ordering in `tool_use` blocks (Swift, Go randomise). (PC)

## Isolation and platforms
- Organisations never share caches. Workspace isolation on Claude API, Claude Platform on AWS, Microsoft Foundry ("each workspace builds its own cache"). Google Cloud (Google managed) and Amazon Bedrock: isolated by organisation only. (PC)
- Exact matching: 100% identical prompt segments incl. text and images up to the marked block. Caching does not change output. (PC)
- Caching is ZDR eligible (excludes Covered Models): KV representations and hashes held in memory only, minimum lifetime 5m/1h then promptly deleted. HIPAA eligible. (PC)
- Managed Agents: caching always on, 5-minute lifetime by default (Beta on Claude API, CP on AWS, Google Cloud Anthropic managed). (PC)

## Usage fields and rate limits
- `cache_creation_input_tokens` (written now), `cache_read_input_tokens` (read), `input_tokens` = tokens after the last breakpoint, not cached. Total input = read + creation + input_tokens. In `usage` (or `message_start` when streaming). (PC)
- Claude API default ITPM counts `input_tokens` and `cache_creation_input_tokens`; `cache_read_input_tokens` do NOT count. Example: 2M ITPM with 80% hit rate -> 10M total input tokens/min. (RL) Ramp limits also exclude cache reads. (RL) The live RL page names no per-model exception (the bundled skill mentioned Haiku 3.5; not in live docs).
- 1h cache use case includes "improve your rate limit utilization, because cache hits are not deducted against your rate limit". (PC)
- Console Usage page shows cache rate for input tokens. (RL)

## Cache diagnostics (CD)
- Opt in with a `diagnostics` object on every request: `previous_message_id: null` first, then the previous response `id`. Response `diagnostics.cache_miss_reason.type`: `model_changed`, `system_changed`, `tools_changed`, `messages_changed`, `previous_message_not_found` (no fingerprint: previous request omitted the object, different workspace, too old), `unavailable` (e.g. `tool_choice`, `thinking`, `context_management`, `output_config`, `output_format` or beta headers differ). `diagnostics: null` = nothing diverged before last breakpoint (not proof of a hit). Platforms: Claude API and Google Cloud (Anthropic managed) only; not Managed Agents. Fingerprints scoped to organisation and workspace.

## Batches (PC FAQ, BP)
- Caching works with Message Batches; discounts stack; hits are best effort (typically 30-98%). Tips: identical `cache_control` blocks in every request; steady stream of requests; share as much as possible. Recommended: send one request with the shared prefix and a 1h block, wait for it to complete, then submit the rest (batches often take 5 min to 1 h). `max_tokens: 0` not allowed in a batch. (PC, BP)

## Files API
- The Files API page says nothing about caching. Document/image blocks in user turns are cacheable (PC), and Files are workspace-scoped (existing FACTS line 10). No documented special caching behaviour for `file_id` sources.

## FACTS.md check
- Lines 24, 29-36 and 116 agree with the live docs. Line 31 "Up to 4 breakpoints. The lookback window is 20 blocks per breakpoint" is right; could add "counting the breakpoint itself" and the tool_use/tool_result run = one position rule.
- Line 33: correct, but the minimums are stated for Claude API, CP on AWS, Google managed and Foundry; Bedrock points to AWS docs. Opus 4.7's 2,048 group also includes Mythos Preview.
- Bundled skill reference's invalidation table has its Yes/No columns inverted relative to the live doc (live doc: tool definitions invalidate everything); FACTS.md line 30 follows the live doc and is right.

## Organisations, workspaces, keys, limits and reporting (verified against live docs, Dec 2026)


Sources (all fetched as .md):
- WS = https://platform.claude.com/docs/en/manage-claude/workspaces
- KEYS = https://platform.claude.com/docs/en/manage-claude/api-keys
- AKEYS = https://platform.claude.com/docs/en/manage-claude/admin-api-keys
- ADMIN = https://platform.claude.com/docs/en/manage-claude/admin-api
- RL = https://platform.claude.com/docs/en/api/rate-limits
- RLAPI = https://platform.claude.com/docs/en/manage-claude/rate-limits-api
- UCA = https://platform.claude.com/docs/en/manage-claude/usage-cost-analytics-api
- UCL = https://platform.claude.com/docs/en/manage-claude/usage-cost-api (legacy)
- CCA = https://platform.claude.com/docs/en/manage-claude/claude-code-analytics-api
- ADMINIS = https://platform.claude.com/docs/en/manage-claude/administering-claude
- RET = https://platform.claude.com/docs/en/manage-claude/api-and-data-retention
- CPAWS = https://platform.claude.com/docs/en/build-with-claude/claude-platform-on-aws

## Organisation / workspace structure
- Workspaces "organize your API usage within an organization ... while maintaining centralized billing and administration". (WS)
- Every org has a default workspace: cannot be renamed, archived or deleted; "has no member list of its own, because access to it follows each member's organization role". It has a real `wrkspc_` ID; List Workspaces includes it only with `include_default=true`; Get Workspace returns `"name": "Default"`. (WS)
- Max 1,000 workspaces per org by default (archived and default don't count); at the limit create returns 400 `Workspace limit reached`. (WS)
- "Only organization admins can create workspaces." (WS)
- "Apart from organization-level requests, such as Admin API requests, every request runs in exactly one workspace. It can only access resources within that workspace." Workspace-scoped resources: Files, Message Batches, Skills; prompt caches isolated by workspace on the Claude API and some cloud platforms. MCP tunnels are created in a workspace, but the cap of 10 active tunnels is organisation-wide. (WS)
- Responses carry `anthropic-workspace-id` (plus `request-id`, `anthropic-organization-id`); absent on Admin API requests and on failures before auth (e.g. 401). Use it to confirm which workspace's usage, cost and rate limits a request counted toward. (WS)
- Archiving a workspace can't be undone and archives every Developer API key created for it within seconds; org-scoped keys can no longer act in it; historical data kept for reporting. (WS)
- Parent organisation (comes with Claude Enterprise) holds linked Console and Enterprise orgs; SSO set on the parent; some features (e.g. Compliance API) turned on once for the parent. A Console org "can also stand alone". (ADMINIS)

## Claude Code workspace
- Created automatically when a member first signs in to Claude Code with a Console account; Claude Code mints a per-user API key there (you can't create keys there manually); a Claude Code key stops working when its owner is removed. (WS)
- "Claude Code usage is rate-limited separately, and admins can cap its share of the organization's limits." "It is the only workspace that supports per-user monthly spend limits." Archiving it disables Claude Code sign-in through Console billing for the whole org. (WS)
- Claude Code workspace limits are checked separately: requests over its limit "can instead receive a 429 that carries a `retry-after` header". (RL)

## Roles
- Org roles: user (playground), claude_code_user (playground + Claude Code), developer (playground + manage API keys), billing (playground + billing), admin (all + manage users). (ADMIN)
- Workspace roles: Workspace User (playground only), Workspace Limited Developer (`workspace_restricted_developer`; Console-only restrictions, "aren't a security control"), Workspace Developer, Workspace Admin, Workspace Billing (inherited from org billing; can't be assigned manually). (WS)
- Org admins automatically get Workspace Admin in all workspaces; org billing members get Workspace Billing; org users and developers must be added to each workspace explicitly. Org admins/billing can't be removed from workspaces while they hold those roles. (WS)
- Workspace User and Workspace Billing roles can't send Messages requests (403 `permission_error`). (KEYS)

## Developer API keys (changed model: personal / service account / legacy workspace keys)
- Key types by **Linked account**: **personal key** (acts as you, stops when you leave), **service account key** (acts as a service account, stops when the service account is archived; keeps working if the creating user is removed), **workspace key (legacy)** (acts as no one; stops when its workspace is archived). Use personal or service account keys for new integrations. (KEYS, WS)
- Scope: a personal or service account key is "scoped to one workspace or to the organization". Org-scoped key: "Each Claude API request must name a workspace in the `anthropic-workspace-id` header"; omitting it → 400 `invalid_request_error`; workspace outside reach → 404 `not_found_error`. Admin API requests refuse the header. (KEYS)
- Who can create: personal key scoped to one workspace: Workspace Developer / Limited Developer / Admin there (plus org developers who are members); personal key scoped to the org: org developers and admins; service account key: org admins; legacy workspace key: workspace developer/limited developer/admin. Org admin can turn off key creation org-wide or only in the default workspace (Security page). (KEYS)
- Key expiration chosen at creation (3h, 1d, 7d, 30d, custom, Never), can't be changed afterwards; expired key → 401. Admin API reports `expires_at`. (KEYS)
- Admin API key list fields: `principal` (user_actor / service_account_actor / null for workspace key) and `scope` (`{"type":"workspace","workspace_id":...}` or `{"type":"organization"}`). (ADMIN)

## Admin keys and Admin API
- "There are two kinds of API key": Developer API key (calls Claude: Messages, Files, Managed Agents) and Admin API key (manages and reports). "An Admin API key can't call Claude." (AKEYS)
- Console Admin key: secret starts `sk-ant-admin01-`; needs org admin role to create; created on Admin keys page; "belongs to the organization, not to a person"; has no scopes. Works with: Admin API, Usage and Cost Analytics API, legacy Usage and Cost API, Rate Limits API, Claude Code Analytics API, Compliance API Activity Feed. (AKEYS)
- Admin API accepts: Console Admin API key; OAuth token with `org:admin` scope; or a personal/service account key **scoped to the organization** (with its linked account's permissions). "Keys scoped to a single workspace, including workspace keys, don't work." Service accounts, federation issuers and rules accept only an `org:admin` OAuth token. (ADMIN, WS)
- "The Admin API isn't available to organizations on the claude.ai Team plan, and an individual Claude Console account can't create an Admin API key." (ADMIN)
- Claude Platform on AWS: only workspace, external key (CMEK), telemetry destination, compliance settings, and Usage and Cost Analytics endpoints; platform credentials, not Admin API keys. Google Cloud (Anthropic managed): workspace, external key, Usage and Cost Analytics, legacy usage report, and the **read** Rate Limits endpoints. (ADMIN)
- Org rate limits cannot be updated through the API ("For an organization: No"); request a tier increase instead. (RLAPI)

## Limits
- Two kinds: spend limits (max monthly cost) and rate limits (RPM, ITPM, OTPM per model class). "The API enforces service-configured limits at the organization level, but you can also set user-configurable limits for your organization's workspaces." (RL)
- Tiers: placed automatically "based on usage history and account standing"; new orgs may start in an **Evaluation tier** below standard limits. Higher limits/spend cap: **Request tier increase** on the Console Rate limits page (CP on AWS: **Request higher limits**). Custom tier via sales. (RL)
- Monthly spend caps: Start $500, Build $1,000, Scale $200,000, Custom none. At the tier cap: HTTP **429** `rate_limit_error`, **no `retry-after`**, `error.details.error_code` = `enforced_spend_limit_reached`; paused until 00:00 UTC on the 1st of next month; retries (incl. SDK automatic retries) fail. (RL)
- Your own spend limit (below the tier cap; can't exceed it): HTTP **400** `invalid_request_error`, message starts `You have reached your specified API usage limits` or `You have reached your specified workspace API usage limits`; raise or remove to restore sooner. (RL)
- Workspace limits "can keep a workspace below your organization's limits, but they can't raise those limits". "If not set, workspace limits match the organization's limits." "Organization-wide limits always apply, even if workspace limits add up to more." Workspace limits are set per limiter type (RPM, ITPM, OTPM). (WS, RL)
- RL example: org 40,000 ITPM; one workspace limited to 30,000 ITPM; "The other 10,000 input tokens per minute, plus any of the 30,000 that workspace doesn't use, stay available to other workspaces." (i.e. a workspace limit is a ceiling, not a reservation.) (RL)
- Rate Limits API stores a workspace value above the org limit "but still enforces the lower of the two"; response shows `org_limit`. Changes "take effect within about an hour". Setting workspace rate limits is not available on Claude Platform on AWS. Settable limiter types incl. `requests_per_minute`, `input_tokens_per_minute`, `output_tokens_per_minute`, `input_tokens_per_minute_cache_aware`, `tokens_per_minute`, `tokens_per_day`, `tool_uses_per_second`, `fast_itpmca`, `fast_otpm`. `value: null` clears the override. Endpoints: `GET /v1/organizations/rate_limits`, `GET /v1/organizations/workspaces/{id}/rate_limits` (`include_inherited=true`), `POST /v1/organizations/workspaces/{id}/rate_limits/{rate_limit_id}`. (RLAPI)
- Default-workspace spend limit might not count or stop some usage there (Console playground, Managed Agents sessions, Claude Code/Desktop signed in with a Console account using the default workspace); the org spend limit applies to all of it. Not available on CP on AWS or Google Cloud (Anthropic managed). (WS, RL)
- No per-API-key spend or rate limit is described anywhere; per-user monthly spend limits exist only in the Claude Code workspace. (WS, RL; absence inferred)
- Ramp limits: 429 `ramp_limit_exceeded` after a sharp usage increase even under ITPM/OTPM; grow by at most one step per minute; Batches are not subject to ramp limits. (RL)
- Rate limits shared across `inference_geo` values. Batches have their own limits (Start 1,000 RPM / 200,000 queued). Managed Agents: create 300 RPM, read 1,200 RPM per org. (RL)
- CP on AWS: same spend caps; new orgs start on Start; tier rises automatically with a history of paid AWS Marketplace invoices; Rate limits page shows "Custom tier" badge for every org; per-workspace rate limit configuration not available; workspace spend limits can be set (Admin role). ZDR/HIPAA/CMEK orgs can't use the Request higher limits form. (RL, CPAWS)

## Rate-limit headers
- `retry-after`; `anthropic-ratelimit-requests-{limit,remaining,reset}`, `anthropic-ratelimit-tokens-*`, `anthropic-ratelimit-input-tokens-*`, `anthropic-ratelimit-output-tokens-*`, `anthropic-priority-input/output-tokens-*` (Priority Tier). "The `anthropic-ratelimit-tokens-*` headers display the values for the most restrictive limit currently in effect. For instance, if you have exceeded the workspace per-minute token limit, the headers contain the workspace per-minute token rate limit values." Read `anthropic-workspace-id` to see which workspace a request counted against. (RL)

## Reporting
- Usage and Cost Analytics API (beta, header `anthropic-beta: analytics-usage-cost-2026-08-24`): `GET /v1/organizations/analytics/usage` (tokens, requests) and `/cost` (USD; `amount` after discounts before credits, `list_amount`, decimal strings in cents). Group by up to five dimensions (e.g. `model`, `workspace_id`, `api_key_id`, `service_tier`, `actor`, `product`); `/cost` also `cost_type`, `token_type` (not counted). `starting_at` ≥ 2026-01-01, within 365 days; max 31 days per request; `1m` buckets max 24h. Data typically within 4h, up to 24h; `data_refreshed_at`. Default workspace reported under its real ID. Unknown ID filters match nothing (no error). Credential: Console Admin key or other Admin credential; Enterprise `read:analytics` key. Priority Tier requests show on /usage but add zero token cost on /cost. (UCA)
- `actor` dimension: personal/service account keys show the linked identity as actor and key ID in `api_key_id`; legacy workspace keys show the key itself as actor; Console and WIF requests have `api_key_id: null`. Per-user Claude Code cost: `products[]=claude_code&group_by[]=actor`. (UCA)
- CP on AWS: both analytics endpoints, IAM `ListAccountUsage` / `ListAccountCost`; "Each request covers only the workspaces in the AWS region of the endpoint you call". Google Cloud (Anthropic managed): org-level base URL, `usageAnalytics.list` / `costAnalytics.list`. (UCA)
- Parent organisation: a `read:analytics` key at parent level reports across child orgs; `group_by[]=organization_id`; leaves out child orgs with HIPAA readiness. (UCA)
- Legacy Usage and Cost API: `/v1/organizations/usage_report/messages` (~30 min latency; polling once per minute OK) and `/v1/organizations/cost_report` (daily only; excludes Priority Tier). Default workspace `workspace_id: null`. Playground usage has `api_key_id: null`. Not available to Enterprise orgs; CP on AWS has neither; Google-managed only the usage report. (UCL, admin-api.md reference)
- Claude Code Analytics API: `GET /v1/organizations/usage_report/claude_code`, daily aggregates for one day (`starting_at` YYYY-MM-DD); sessions, lines added/removed, commits, PRs, tool accept/reject (Edit, MultiEdit, Write, NotebookEdit), tokens and estimated cost by model; actor `user_actor` (email) or `api_actor` (key name); data delay up to 1h; no real-time (use OpenTelemetry). Admin credentials; workspace-scoped keys don't work. Claude API only: on CP on AWS use the Console Usage page. Doesn't include usage from Pro/Max/Team/Enterprise subscription sign-ins (use Enterprise Analytics API, claude.ai dashboard, or OpenTelemetry). (CCA)

## Separate organisations vs workspaces
- ZDR: "enabled per organization; each new organization requires ZDR to be enabled separately by your account team, and enablement does not automatically extend to other organizations under the same account." (RET)
- Covered Models (Fable/Mythos 5.x) need 30-day retention; an org with Legacy ZDR can enable 30-day retention **for a specific workspace only** (Console Data retention page); "The Default Workspace always follows the organization's setting, so use another workspace." (RET)
- HIPAA readiness "is enforced at the organization level. If you need both HIPAA-ready and general-purpose API access, use separate organizations for each." Enabling it is permanent; non-eligible features return 400. (RET)
- ZDR orgs can't call the API from a browser (CORS rejected). (RET)
- Different orgs never share prompt caches; workspace cache isolation on Claude API (see FACTS). Workspaces keep centralised billing; separate orgs (inferred) have separate billing, tiers, limits and admin.
