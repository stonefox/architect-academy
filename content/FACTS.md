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
- (Dec 2026 docs: an Admin API key can only **view and test** API tracing destinations; creating or changing one needs a CLI admin sign-in or an `org:admin` token.)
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
- Tool results go in a **user** message immediately after the assistant tool_use turn (sent back unchanged), with one tool_result per tool_use matched by `tool_use_id`. tool_result blocks come **first** in the content array, and text before them is a 400. Text after them is allowed but causes empty end_turn responses ("Never add text blocks immediately after tool results"). (Dec 2026 docs: text after the results is only allowed when the turn called client tools alone. If the turn also called a server tool with no result yet, or has pending programmatic calls, the message must hold only `tool_result` blocks, or the request returns 400.)
- Parallel tool calls: all results go in ONE user message. A call you skip still gets a tool_result with `is_error: true`.
- `disable_parallel_tool_use` goes inside tool_choice. With auto it allows at most one tool; with any or tool, exactly one.
- tool_choice: auto (default with tools), any, tool (+name), none. With any/tool the response starts with the tool call, so there's no text before it. Manual extended thinking does not allow any/tool. **Opus 5.5, Sonnet 5.5, Fable/Mythos 5.1–5.2 reject any/tool with a 400**; use auto + `strict: true` + instruction.
- `strict: true` on a tool definition guarantees schema-valid inputs.
- Server tools (web search, web fetch, code execution) run on Anthropic's side. You don't send tool_result for them. (Dec 2026 docs: when a server tool and a client tool are called in the same parallel group, the API doesn't run the server tool; `stop_reason` is `tool_use`, and you must resend the same `tools` array or get a 400.)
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
| Operated by | Anthropic | **Anthropic** (inside AWS) | **AWS** | Anthropic | **Google** | **Anthropic** on both options: Hosted on Azure (Azure infrastructure) or Hosted on Anthropic |
| Billing | Anthropic | AWS Marketplace (Claude Consumption Units) | AWS native | Google Cloud Marketplace | Google Cloud | Azure Marketplace (CCUs, no commitment) |
| Auth | Console API key | IAM SigV4 or a CP-on-AWS API key made in the AWS console (standard Console keys **don't work**); no OAuth | Bedrock service role, IAM role (12h) or bearer tokens; IAM SigV4 or a Bedrock API key on both mantle and the legacy runtime | IAM roles claude.admin, claude.user, claude.viewer | Google ADC, roles/aiplatform.user | API key or **Entra ID** token (Entra required for Mythos) |
| Workspaces | Yes | Yes, bound to one AWS region, `anthropic-workspace-id` header, IAM-based membership | No | Yes, workspace ID in URL | No | No (resources and deployments) |
| Rate limits | Anthropic tiers | **Anthropic tiers** (new orgs start at Start) | **AWS quotas** (default 2M input TPM) | Anthropic | Google | Azure; no Anthropic rate-limit headers |
| Model IDs | claude-opus-5-5 | **Same as first-party** | anthropic.claude-opus-5-5 with a global./us./eu./jp./au. prefix on runtime; a bare ID fails in most regions | Same | claude-opus-5-5 (older: @date) | **Deployment name** |
| Residency | inference_geo global/us (+10%), workspace geo | inference_geo global/us (1.1×); region doesn't pin inference | Regional endpoints / CRIS (eu. etc.) for residency, +10% over global on 4.5+ | inference_geo global/us (1.1×), location global; workspace geo is read-only | Global, multi-region **us or eu**, or regional (regional only up to Sonnet 4.6), +10% for regional or multi-region | Global Standard or **US Data Zone**; Hosted on Anthropic is Global only; no EU |
| New models | Day one | Typically same day | Bedrock release schedule, varies by region | | Lifecycle dates may differ | Follows Claude API lifecycle |
| ZDR | Per org, via sales | On request | AWS governs data handling | Same as API | Google governs | Azure-hosted stores retained content on Azure |

Feature gaps (docs lists):
- **Claude Platform on AWS**: "full feature parity with the first-party Claude API" apart from fast mode, OpenAI-compatible endpoints, OAuth, the Claude Code Analytics API and parts of the Admin API. It has Files, Batches, code execution, Skills, all caching (5m, 1h, automatic), Managed Agents, and an MCP connector for public servers.
- **Bedrock**: no Files API or URL sources, no Message Batches API, no code execution, no web fetch, no Agent Skills, no MCP connector, no Admin/Usage/Compliance APIs. Neither endpoint has server-side tools (code execution, web search, web fetch). The legacy runtime also lacks automatic caching (use explicit breakpoints). Citations, structured outputs and caching work. Managed Agents is available on Bedrock with its own client. Fable 5.2 and Mythos 5.2 aren't on Bedrock (mantle).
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

## Claude telemetry and monitoring (verified against live docs, Dec 2026)


Sources: CC = https://code.claude.com/docs/en/<page>.md ; PL = https://platform.claude.com/docs/en/<page>.md

## Claude Code OpenTelemetry: turning it on
- Claude Code exports metrics (time series, metrics protocol), events (logs/events protocol) and, optionally, traces (beta). Your own backend; opt-in; "sent only to the OTel endpoint you configure, never to Anthropic". (CC monitoring-usage)
- Required: `CLAUDE_CODE_ENABLE_TELEMETRY=1`, then exporters: `OTEL_METRICS_EXPORTER` (`otlp`, `prometheus`, `console`, `none`, comma-separated) and `OTEL_LOGS_EXPORTER` (`otlp`, `console`, `none`). Both optional; configure only what you need. (CC monitoring-usage)
- Endpoint/protocol: `OTEL_EXPORTER_OTLP_ENDPOINT`, `OTEL_EXPORTER_OTLP_PROTOCOL` (`grpc`, `http/json`, `http/protobuf`; defaults to `http/protobuf` for a valid http(s) endpoint on v2.1.323+; set `grpc` for e.g. `http://localhost:4317`). Per-signal overrides `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT/_PROTOCOL/_HEADERS`, `..._LOGS_...`, `..._TRACES_...`. Per-signal headers are merged with `OTEL_EXPORTER_OTLP_HEADERS`; per-signal endpoint/protocol replace the generic one. (CC monitoring-usage)
- Export intervals: `OTEL_METRIC_EXPORT_INTERVAL` default 60000 ms; `OTEL_LOGS_EXPORT_INTERVAL` default 5000 ms; `OTEL_TRACES_EXPORT_INTERVAL` default 5000 ms. (CC monitoring-usage, agent-sdk/observability)
- Verify: metrics setup -> look for `claude_code.session.count`; logs-only -> submit a prompt and look for `claude_code.user_prompt`. Failures show as `[3P telemetry]` errors in `claude --debug-file <path>`; `[Anthropic telemetry]` lines are Anthropic's own separate telemetry. (CC monitoring-usage)
- Metrics temporality default `delta` (`OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=cumulative` to change). (CC monitoring-usage)
- Dynamic headers: `otelHeadersHelper` setting (script printing JSON headers), runs at startup and every 29 min by default (`CLAUDE_CODE_OTEL_HEADERS_HELPER_DEBOUNCE_MS`). Only for `http/protobuf` and `http/json`; with `grpc` only static headers are used. If the helper fails, nothing is exported. (CC monitoring-usage)
- mTLS: http protocols use `CLAUDE_CODE_CLIENT_CERT`, `CLAUDE_CODE_CLIENT_KEY` (+ `NODE_EXTRA_CA_CERTS`); grpc uses `OTEL_EXPORTER_OTLP_CLIENT_KEY`/`_CLIENT_CERTIFICATE` (+ `OTEL_EXPORTER_OTLP_CERTIFICATE`). (CC monitoring-usage)
- Claude Code does not pass `OTEL_*` variables to subprocesses (Bash tool, hooks, MCP servers, language servers). (CC monitoring-usage)
- Prometheus-only exporter drops the `USD`, `tokens`, `s` units so the scrape stays valid. (CC monitoring-usage)

## Enforcing it for an organisation
- Admins set the vars in the `env` block of managed settings (example sets `CLAUDE_CODE_ENABLE_TELEMETRY`, both exporters, protocol, endpoint, headers). (CC monitoring-usage)
- Project `.claude/settings.json` and `.claude/settings.local.json` CANNOT turn telemetry on, choose where it goes or capture content: Claude Code ignores there `CLAUDE_CODE_ENABLE_TELEMETRY`, `CLAUDE_CODE_ENHANCED_TELEMETRY_BETA`, exporter selectors `OTEL_LOGS_EXPORTER`/`OTEL_METRICS_EXPORTER`/`OTEL_TRACES_EXPORTER`, `OTEL_LOG_USER_PROMPTS`/`_ASSISTANT_RESPONSES`/`_TOOL_CONTENT`/`_TOOL_DETAILS`, `OTEL_EXPORTER_OTLP_*` ending `_ENDPOINT/_HEADERS/_PROTOCOL/_CERTIFICATE/_CLIENT_KEY/_INSECURE`, Prometheus host/port, `OTEL_RESOURCE_INCLUDE_HOST`, `OTEL_LOG_RAW_API_BODIES`. Only "off" values still apply from project settings (`none` for selectors; `0` for the content flags). Requires v2.1.282+. `/status` or `claude doctor` lists ignored names. `-p`/Agent SDK runs show no notice. (CC settings-reference "Variables Claude Code ignores in env"; CC monitoring-usage)
- Managed settings lock the destination: managed `OTEL_EXPORTER_OTLP_ENDPOINT` removes every developer-set per-signal endpoint; managed `..._PROTOCOL` removes developer per-signal protocols; managed `..._HEADERS`/`_CLIENT_KEY`/`_CLIENT_CERTIFICATE` removes developer per-signal versions AND every developer-set endpoint variable. (v2.1.217+ for the removal; before that per-key precedence let a user per-signal endpoint redirect a signal.) (CC monitoring-usage)
- Exporter selectors (`OTEL_METRICS_EXPORTER`, `OTEL_LOGS_EXPORTER`, `OTEL_TRACES_EXPORTER`) follow normal per-key precedence: "A developer's setting can still disable a signal or switch it to the console exporter, so set the selectors in managed settings too if you need them locked." (CC monitoring-usage)
- Enterprise Admin Console "OTLP endpoint" (Telemetry & updates) overrides endpoint/protocol/cert vars for terminal sessions that export there, even a managed `OTEL_EXPORTER_OTLP_ENDPOINT`. Cowork OTel form (claude.ai Data and privacy) applies to Cowork only. (CC monitoring-usage)
- Cloud sessions: set vars in server-managed settings `env` (not Claude Tag sessions) or the cloud environment's variables (reaches Claude Tag); collector domain must be on the environment's network allowlist; do not put collector tokens in environment variables. (CC monitoring-usage)

## What is exported
- Metrics: `claude_code.session.count`, `claude_code.lines_of_code.count`, `claude_code.pull_request.count`, `claude_code.commit.count`, `claude_code.cost.usage` (USD), `claude_code.token.usage` (tokens; `type` = input/output/cacheRead/cacheCreation), `claude_code.code_edit_tool.decision`, `claude_code.active_time.total` (s). Meter `com.anthropic.claude_code`. (CC monitoring-usage)
- Cost metrics are approximations; for billing see costs page. Costs are list price unless the `modelPricing` managed setting gives contracted rates (v2.1.242+; changes what is reported, not what is charged). (CC monitoring-usage, costs)
- Events (need `OTEL_LOGS_EXPORTER`): `claude_code.user_prompt`, `assistant_response`, `tool_result`, `api_request` (cost_usd, tokens, duration_ms, ttft_ms, request_id), `api_error` (emitted once after retries exhausted; `attempt`), `api_refusal`, `api_request_body`/`api_response_body` (only with `OTEL_LOG_RAW_API_BODIES`), `tool_decision`, `permission_mode_changed`, `auth`, `mcp_server_connection`, `plugin_installed`, `skill_activated`, `hook_*`, `compaction`, `subagent_completed`, `managed_settings_resolved`, and more. `prompt.id` links all events from one prompt (events only, never metrics). (CC monitoring-usage)
- Traces (beta): off by default; need `CLAUDE_CODE_ENABLE_TELEMETRY=1` AND `CLAUDE_CODE_ENHANCED_TELEMETRY_BETA=1` (or `ENABLE_ENHANCED_TELEMETRY_BETA`) plus `OTEL_TRACES_EXPORTER`. Spans: `claude_code.interaction` root, `claude_code.llm_request`, `claude_code.tool` (children `claude_code.tool.blocked_on_user`, `claude_code.tool.execution`), `claude_code.hook` (needs detailed beta tracing). Bash subprocesses get `TRACEPARENT`. `-p` and Agent SDK runs read inbound `TRACEPARENT`; interactive sessions ignore it. (CC monitoring-usage)
- Resource attributes: `service.name` `claude-code` (or `claude-code-desktop` for Desktop Code tab), `service.version`, `os.type`, `os.version`, `host.arch`; `host.name`/`host.id` only with `OTEL_RESOURCE_INCLUDE_HOST=1` (v2.1.326+, resource block only, not metric datapoints). (CC monitoring-usage)

## Attributes for slicing
- Standard attributes on all metrics/events: `session.id` (default on, `OTEL_METRICS_INCLUDE_SESSION_ID`), `app.version` (default off), `app.entrypoint` (default off, `OTEL_METRICS_INCLUDE_ENTRYPOINT`), `organization.id` (when authenticated), `user.account_uuid` and `user.account_id` (when authenticated; default on, `OTEL_METRICS_INCLUDE_ACCOUNT_UUID`), `user.id` (random anonymous install ID in `~/.claude.json`, always), `user.email` (when available), `terminal.type`, `vcs.*` repo attributes (default off, `OTEL_METRICS_INCLUDE_REPOSITORY`, v2.1.269+), custom keys from `OTEL_RESOURCE_ATTRIBUTES`. (CC monitoring-usage)
- `OTEL_RESOURCE_ATTRIBUTES` (e.g. `department=engineering,team.id=platform,cost_center=eng-123`) are added to every metric datapoint and event; no spaces allowed, percent-encode. `OTEL_METRICS_INCLUDE_RESOURCE_ATTRIBUTES=false` keeps them out of datapoint labels. Custom keys don't override built-in `user.id`/`session.id`. (CC monitoring-usage)
- "When Claude Code authenticates with a direct API key, or against Amazon Bedrock, Google Cloud's Agent Platform, or Microsoft Foundry, there is no Claude account in the session and only `user.id` and `session.id` are populated. In these deployments, attach user identity yourself with `OTEL_RESOURCE_ATTRIBUTES`, set per user through the managed settings file or a launch wrapper." (CC monitoring-usage, Audit security events)
- Claude apps gateway `/login` sessions stamp `user.id` (IdP subject), `user.email`, `user.groups`, `identity.source: gateway-oidc`. (CC monitoring-usage)

## Content: off by default, and the flags
- Default: prompt content not collected (only `prompt_length`); response text redacted (`response_length` only); tool arguments not logged; raw file contents/code not in metrics or events. (CC monitoring-usage Security and privacy)
- `OTEL_LOG_USER_PROMPTS=1`: prompt text on `user_prompt` in BOTH `prompt` and `prompt_text` attributes (a collector rule that masks by name must name both); also `user_prompt` attribute on `claude_code.interaction` span when tracing. (CC monitoring-usage)
- `OTEL_LOG_ASSISTANT_RESPONSES=1`: response text; when unset it falls back to `OTEL_LOG_USER_PROMPTS`, so set `=0` to keep responses redacted while logging prompts. (CC monitoring-usage)
- `OTEL_LOG_TOOL_DETAILS=1`: `tool_parameters` (Bash commands, MCP server/tool names, skill names) on `tool_result`/`tool_decision`, `tool_input` arguments (values >512 chars truncated, total ~4K chars), real names on cost/token metrics. Without it, user-configured MCP tools show `tool_name` "mcp_tool" and no arguments. (CC monitoring-usage)
- `OTEL_LOG_TOOL_CONTENT=1`: `tool.output` span event with file contents and command output; requires tracing; truncated at 60 KB (`CLAUDE_CODE_OTEL_CONTENT_MAX_LENGTH`). (CC monitoring-usage)
- `OTEL_LOG_RAW_API_BODIES=1` (inline, truncated 60 KB) or `file:<dir>` (untruncated files): full Messages API request/response JSON; "implies consent to everything" the other content flags reveal; extended thinking always redacted. (CC monitoring-usage)
- `user.email` is included when authenticated via OAuth; sent only to your endpoint. (CC monitoring-usage)

## Agent SDK
- The Agent SDK "does not produce telemetry of its own"; it runs the Claude Code CLI as a child process, which exports directly. Configure with env vars in the process environment or `options.env`. Python `env` is merged on top of the inherited environment; TypeScript `env` REPLACES it (spread `...process.env`). (CC agent-sdk/observability)
- Do not use the `console` exporter with the SDK: stdout is the SDK's message channel. (CC agent-sdk/observability)
- Exporter errors fail silently by default; `CLAUDE_CODE_OTEL_DIAG_STDERR=1` surfaces them (v2.1.179+). Short-lived processes can lose buffered telemetry; lower export intervals. (CC agent-sdk/observability)
- SDK auto-injects `TRACEPARENT`/`TRACESTATE` into the CLI so `claude_code.interaction` nests under the app's span. Identity attributes identify the service credential, not end users: add `enduser.id`/`tenant.id` via `OTEL_RESOURCE_ATTRIBUTES` per `query()`. `OTEL_SERVICE_NAME` overrides `claude-code`. (CC agent-sdk/observability)

## Other Claude Code usage reporting (not OTel)
- `/usage` shows session cost (list-price estimate), token usage; `/cost` and `/stats` are aliases of `/usage`. Totals reset on `/clear` (v2.1.211+). (CC commands, costs)
- Analytics dashboards: Team/Enterprise at `claude.ai/analytics/claude-code` (Admins/Owners; usage, contribution metrics with GitHub app (public beta; not with ZDR), leaderboard, CSV); API at `platform.claude.com/claude-code` (UsageView permission: Developer, Billing, Admin, Owner, Primary Owner; lines accepted, accept rate, active users, sessions, spend; team insights per user). Console spend figures are estimates; actual costs on the Cost page. (CC analytics)
- Claude Code Analytics API: `GET /v1/organizations/usage_report/claude_code?starting_at=YYYY-MM-DD`, Admin API key (or `org:admin` OAuth / org-scoped key; workspace keys don't work); daily aggregates per actor (`user_actor` email or `api_actor` key name); data up to 1 hour delay; "No, this API provides daily aggregated metrics only. For real-time monitoring, consider using the OpenTelemetry integration"; free; only tracks Claude Code usage on the Claude API (not subscription-plan sign-ins, not cloud providers). Not on Claude Platform on AWS (use Console Usage page). (PL manage-claude/claude-code-analytics-api)
- Enterprise plan: Claude Enterprise Analytics API, key with `read:analytics` scope created by Primary Owner at claude.ai/analytics/api-keys; not on Teams. (CC analytics, costs)
- Cloud providers (Bedrock, Agent Platform, Foundry): "Claude Code does not send metrics from your cloud back to Anthropic, so the analytics dashboards and the Claude Code Analytics API do not cover this usage." Per-user attribution: OpenTelemetry, a Claude apps gateway, or an LLM gateway. (CC costs)
- "OpenTelemetry export works on every setup and is the only option that streams per-user token and cost metrics into your own observability stack in near real time." (CC costs)

## Anthropic's own telemetry (separate from your OTel)
- Two kinds: Metrics (latency, reliability, usage; "never include your code, prompts, or file paths"; opt out `DISABLE_TELEMETRY=1`) and Error reports (stack traces, redacted; `DISABLE_ERROR_REPORTING=1`). `/feedback` (also `/bug`, `/share`) sends conversation history including code, retained 5 years; `DISABLE_FEEDBACK_COMMAND=1`. Surveys `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY=1`. (CC data-usage)
- `CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC`: disables auto-updates, telemetry, error reporting, `/feedback`, release notes, etc. and feature-flag fetching. Setting it to `0` or `false` STILL disables; unset to allow. Doesn't cover WebFetch preflight (`skipWebFetchPreflight`) or official marketplace auto-install. (CC env-vars, data-usage)
- `DISABLE_TELEMETRY` (any non-empty value, `0`/`false` still opts out) also disables feature-flag fetching, which can make Remote Control unavailable; `DISABLE_ERROR_REPORTING` doesn't. (CC env-vars, data-usage)
- Turning telemetry off: "Claude Code stops sending the usage data that feeds your organization's analytics dashboard for the developers the policy reaches." Deliver `DISABLE_TELEMETRY` via managed settings `env`. (CC managed-settings "Turn telemetry off for your organization")
- Defaults by provider: Anthropic metrics/error reports/feedback default OFF on Bedrock, Agent Platform, Foundry, Claude Platform on AWS; surveys and WebFetch check still on. (CC data-usage)

## Claude API OpenTelemetry (beta)
- Beta on every model; Messages API on Claude API, Bedrock, Claude Platform on AWS, Google-managed Claude on Google Cloud, Foundry; Managed Agents on Claude API and Claude Platform on AWS. (PL manage-claude/opentelemetry)
- Two sources: SDK tracing (in-process, set up in code, no permission needed, Python/TS/C#/Go/Java/PHP/Ruby) and API tracing (server-side, sent to a destination added by an org admin in the Console `platform.claude.com/settings/opentelemetry` or Admin API; any client; Claude API and Claude Platform on AWS only). (PL opentelemetry)
- API tracing alone covers each model request in a request, Managed Agents turns, server tools and MCP connector tools the API runs; SDK tracing alone covers client tools run by the tool runner, self-hosted sandbox tools, and other API requests (file uploads). (PL opentelemetry)
- Content modes: `metadata_only` (default) vs `content` (Full content: prompts and responses). HIPAA/FERPA/K-12 restriction: destinations export metadata only regardless; SDK spans unaffected. ZDR: Full content still usable for Messages API (held only in memory). Default content limit 0.75 MB per span. `conversation_id` is exported in both modes. (PL opentelemetry)
- SDK config: `ANTHROPIC_OPEN_TELEMETRY_TRACES_CONTENT_MODE`, `ANTHROPIC_OPEN_TELEMETRY_TRACES_MAX_CONTENT_BYTES`, `ANTHROPIC_OPEN_TELEMETRY_PROPAGATION=false`, `ANTHROPIC_OPEN_TELEMETRY=false`. (PL opentelemetry/sdk)
- API tracing needs: admin role (developer role can view); an OTLP/HTTP endpoint accepting protobuf at an HTTPS URL on port 443 with a hostname (collector default 4318 needs reconfiguring or a LB); don't add `/v1/traces`. Admin API path: sign in to CLI as admin or `org:admin` token for a service account with the admin role; "An API key from the Claude Console, including an Admin API key, can only view and test destinations." (PL opentelemetry/api) [NB: the bundled skill reference says an Admin API key works; the live page says it can't create.]
- Workspaces: All / Selected / All except. Spans go to every enabled destination covering the workspace. Limits: 10 destinations per org (incl. disabled); 1,000 selected workspaces; 20 headers. (PL opentelemetry/api)
- Delivery: at least once (dedupe by trace ID + span ID), best effort (lost spans not resent); disabled on a 3xx redirect or 24 h of failures; spans dropped while disabled. `traceparent` with sampled flag off -> no API span. OpenAI-compatible endpoint emits no span. (PL opentelemetry/api)
- End users: W3C `baggage: user.id=<id>` sets `user.id` on API spans; use an opaque ID; the API drops a `user.id` containing an email address. (PL opentelemetry/sdk)
- Spans are not a complete record of usage; for per-key usage use the Usage and Cost Analytics API grouped by `api_key_id` (typically within 4 hours). (PL opentelemetry)

## Headless Claude Code flags and configuration inheritance (verified against live docs, Dec 2026)


## Bare mode
- `--bare`: "Minimal mode: skip auto-discovery of your hooks and of skills, custom commands, subagents, MCP servers, auto memory, and CLAUDE.md so scripted calls start faster. Skills in a directory you pass with `--add-dir` still load. Claude has access to Bash, file read, and file edit tools. Sets `CLAUDE_CODE_SIMPLE`." (https://code.claude.com/docs/en/cli-reference.md)
- Without `--bare`, `claude -p` "discovers and loads them as an interactive session would, including anything configured in the working directory or `~/.claude`". (https://code.claude.com/docs/en/headless.md)
- In bare mode Claude Code "still reads settings files and their permission rules, but a hook in `~/.claude/settings.json` or an MCP server in the project's `.mcp.json` won't run". `--add-dir` directory: bare loads its `.claude/skills/` but skips its `.claude/commands/` and `.claude/agents/`. (headless.md)
- Bare-mode auth: set `ANTHROPIC_API_KEY` (Console key) or "supply an `apiKeyHelper` in the `--settings` JSON". Bare mode does NOT use the claude.ai login, the Console login, or `CLAUDE_CODE_OAUTH_TOKEN`. Bedrock, Google Cloud's Agent Platform (formerly Vertex AI) and Microsoft Foundry still read their own provider credentials. (headless.md; https://code.claude.com/docs/en/authentication.md: "Bare mode does not read `CLAUDE_CODE_OAUTH_TOKEN`. If your script passes `--bare`, authenticate with `ANTHROPIC_API_KEY` or an `apiKeyHelper` instead.")
- In bare mode "Claude Code reads `apiKeyHelper` only from `--settings`"; "The project's `env` block and helpers such as `awsAuthRefresh` in its settings files still apply". (https://code.claude.com/docs/en/permissions.md, "What runs before you trust a folder")
- Bare mode does not read Anthropic profiles or federation (WIF) variables. (authentication.md)
- What to pass explicitly in bare mode: `--append-system-prompt`/`--append-system-prompt-file`, `--settings <file-or-json>`, `--mcp-config <file-or-json>`, `--agents <file-or-json>`, `--plugin-dir <path>`/`--plugin-url <url>`. (headless.md)
- **Hooks never run in bare mode**, even when passed with `--settings` or in a plugin loaded with a flag; Agent SDK hook callbacks don't run either. "Don't use bare mode for a run that needs these hooks." (headless.md)
- Bare-mode runtime limits (v2.1.286+): only MCP servers supplied on the command line (e.g. `--mcp-config`) connect; no system reminders (no skills list, no file-changed notices); no background commands or background subagents (a command at its timeout stops). (headless.md)
- "`--bare` is the recommended mode for scripted and SDK calls that don't need hooks, and will become the default for `-p` in a future release." (headless.md)
- `CLAUDE_CODE_SIMPLE=1` is equivalent to `--bare`; "MCP tools from `--mcp-config` are still available." (https://code.claude.com/docs/en/env-vars.md)
- Bare mode turns off plugin and skill sync from claude.ai (also `--safe-mode`, and a `--setting-sources` list without `user`). (https://code.claude.com/docs/en/plugins/loading.md; https://code.claude.com/docs/en/skills.md)
- `--safe-mode` differs from `--bare`: it disables customisations for troubleshooting while "Authentication, model selection, built-in tools, and permissions work normally"; some managed configuration stays on. (cli-reference.md)

## Untrusted folders and -p
- WARNING: without `--bare`, `claude -p` runs the hooks in a project's `.claude/settings.json` and connects the servers in its `.mcp.json` "even in a folder you've never trusted", with no trust dialog and no per-server approval. (headless.md)
- For `claude -p`/SDK in a never-trusted folder: hooks, the `env` block and helper commands such as `apiKeyHelper` from the repo are Used; `permissions.allow` rules and `additionalDirectories` in `.claude/settings.json` are NOT used (stderr warning `this workspace has not been trusted`); `.mcp.json` servers are "Connected without asking, approved or not". (permissions.md)
- Docs' options before running `-p` in a repo you didn't write: `--setting-sources user` (reads neither the project's settings files nor its `.mcp.json`); `--bare`; `--settings '{"disableAllHooks": true}'` (setting it only in user settings is not enough because project settings outrank user); `disabledMcpjsonServers` to reject a `.mcp.json` server by name. (permissions.md)

## Other CLI flags (https://code.claude.com/docs/en/cli-reference.md)
- `--setting-sources`: "Comma-separated list of setting sources to load (`user`, `project`, `local`)." Managed is not in the list. In the CLI all three are on by default (plugins/loading.md). Excluding `project` skips project `.claude/rules/` (https://code.claude.com/docs/en/memory.md) and skills/commands/subagents from `--add-dir` directories (permissions.md). Agent SDK sessions "load managed settings even when `settingSources` excludes the user, project, and local files" (https://code.claude.com/docs/en/managed-settings.md).
- `--settings`: path or inline JSON; "Values you set here override the same keys in your `settings.json` files for this session, but most lists merge with theirs." Can't set `Managed` or `Global config` keys. (cli-reference.md; https://code.claude.com/docs/en/settings.md)
- `--mcp-config`: load MCP servers from JSON files or strings; with `-p` waits for pending servers up to `MCP_TIMEOUT` (30 s default). Invalid entries are skipped and the run continues; check `mcp_server_errors` in the `system/init` event (headless.md).
- `--strict-mcp-config`: "Skip the MCP servers configured in places such as `.mcp.json`, `~/.claude.json`, or a plugin, and load the ones you pass with `--mcp-config`." (cli-reference.md)
- `--tools`: "Restrict which built-in tools Claude can use. Use `""` to disable all, `"default"` for the default set, or tool names like `"Bash,Edit,Read"`." "The flag doesn't affect MCP tools; to deny those too, use `--disallowedTools "mcp__*"`."
- `--allowedTools` / `--allowed-tools`: tools that execute without prompting (permission rule syntax). "To restrict which tools are available, use `--tools` instead."
- `--disallowedTools` / `--disallowed-tools`: deny rules. A bare tool name removes the tool from context: `"Edit"`, `"*"` removes every tool, `"mcp__*"` removes every MCP tool. A scoped rule like `Bash(rm *)` leaves the tool available and denies matching calls.
- `--disable-slash-commands`: "Disable all skills and commands for this session".
- `--permission-mode`: `default`, `acceptEdits`, `plan`, `auto`, `dontAsk`, `bypassPermissions`, or `manual` (alias for `default`). Overrides `defaultMode` from settings files.
- `--permission-prompts none` (v2.1.259+): deny anything nothing else resolves, instead of waiting on a permission host; removes `AskUserQuestion`. `permissions.denyInsteadOfPrompting: true` is the persistent equivalent. (headless.md)
- `--max-turns` (print mode only; no limit by default); `--max-budget-usd` (print mode only, client-side estimate, can be exceeded).
- `--output-format` `text` (default) / `json` / `stream-json`; `--json-schema` with `--output-format json` puts output in `structured_output`; if the run ends without valid structured output the field is absent, so check it. Invalid schema exits with `Error: --json-schema is not a valid JSON Schema`. `format` keyword not enforced. (headless.md)
- `--append-system-prompt` appends (keeps tool guidance, safety instructions, coding conventions); `--system-prompt` replaces the entire prompt, dropping tool guidance and safety instructions; can combine a replacement with an append flag. (cli-reference.md)
- `--model`: overrides the `model` setting and `ANTHROPIC_MODEL`. A managed `model` can be changed with `--model`; to limit it deploy `deniedModels` or `availableModels` + `enforceAvailableModels`. (managed-settings.md)
- `--add-dir`: grants file access; Claude Code "doesn't discover most `.claude/` configuration from these directories" (but skills in its `.claude/skills/` do load, also in bare mode).
- `--agents`: define subagents via JSON (with `--print`, also a path to a JSON file, v2.1.281+).
- `--restricted` (v2.1.248+): removes WebFetch and built-in tools that run commands or code, "loads only managed settings and `--settings`", refuses `bypassPermissions`.
- `--no-session-persistence` (print mode only).
- `--plugin-dir` / `--plugin-url`: load a plugin for this session only.

## Permission modes in -p (https://code.claude.com/docs/en/permission-modes.md)
- v2.1.302+: `claude -p` with no permission mode set starts in Manual (`default`) mode; "Calls needing approval are denied unless you approve them with an allow rule, hook, `canUseTool` callback, or `--permission-prompt-tool`." Interactive terminal sessions default to `auto` (v2.1.283+).
- `dontAsk`: auto-denies every call that would prompt; reads in working dirs, read-only Bash, `permissions.allow`/`--allowedTools` matches still run. "Use this mode for CI pipelines". Denies `ask`-rule matches and `AskUserQuestion` even if allowed.
- `permissions.defaultMode` `auto` or `bypassPermissions` in `.claude/settings.json` or `.claude/settings.local.json` doesn't take effect.
- Admins block bypass with `permissions.disableBypassPermissionsMode: "disable"` and auto with `disableAutoMode: "disable"` (then `--permission-mode auto` starts in Manual). `--dangerously-skip-permissions` refuses to run as root/sudo outside a recognised sandbox.

## Settings precedence (https://code.claude.com/docs/en/settings.md)
- Highest first: managed settings > command line (`--settings`) > project local (`.claude/settings.local.json`) > shared project (`.claude/settings.json`) > user (`~/.claude/settings.json`). "Nothing in your own settings files or `--settings` overrides a managed key."
- Lists such as `permissions.allow` merge across levels rather than override.
- Permission rules: "If a tool is denied at any level, no other level can allow it. For example, a managed settings deny can't be overridden by `--allowedTools`, and `--disallowedTools` can add restrictions beyond what managed settings define." (permissions.md)
- Managed-only keys (ignored in user/project files) include `allowManagedPermissionRulesOnly`, `allowManagedHooksOnly`, `allowManagedMcpServersOnly`, `strictPluginOnlyCustomization`, `disableSideloadFlags` (rejects `--plugin-dir`, `--plugin-url`, `--agents`, `--mcp-config` at startup), `managedMcpServers`, `strictKnownMarketplaces`, `blockedMarketplaces`, `forceRemoteSettingsRefresh`. (managed-settings.md)
- Some restrictive keys are honoured from lower scopes over managed, e.g. `disableClaudeAiConnectors: true` from any scope, `permissions.denyInsteadOfPrompting: true` from user or `--settings`. (settings.md)
- `disableAllHooks` outside managed settings disables user, project, local and plugin hooks; managed hooks keep running ("Only managed settings can disable managed hooks"). (https://code.claude.com/docs/en/settings-reference.md)
- `enabledPlugins` precedence: `--add-dir` < user < project < local < flag (`--settings`) < managed; managed `true` force-enables and `false` blocks, "no other source overrides them". (plugins/loading.md)
- Managed CLAUDE.md (`/etc/claude-code/CLAUDE.md` on Linux) can't be excluded with `claudeMdExcludes`; "If a developer starts a session with CLAUDE.md loading turned off altogether, that session doesn't load the managed content either." (memory.md)
- Enterprise skills live in `.claude/skills/` in the managed settings directory; precedence enterprise > personal > project. (skills.md)

## MCP sources and managed MCP (https://code.claude.com/docs/en/managed-mcp.md)
- Sources: project `.mcp.json`, user/local `~/.claude.json`, plugins, claude.ai connectors, `managed-mcp.json`, `managedMcpServers` in managed settings, `--mcp-config`.
- `managed-mcp.json` = exclusive control: users can't use servers in `.mcp.json`, `~/.claude.json` or plugins, and can't add servers with `--mcp-config`. On a workstation, passing `--mcp-config` with the file deployed exits with `You cannot dynamically configure MCP servers when an enterprise MCP config is present`. "The `--strict-mcp-config` flag asks to replace the managed set. If a user passes it while such a file is deployed, Claude Code exits at startup on a workstation and in a cloud session alike."
- `managedMcpServers` (v2.1.259+): remote http/sse servers provided alongside users' own. Without `managed-mcp.json`, `--strict-mcp-config` "leaves provided servers out along with every other configured server", and a same-name `--mcp-config` server replaces the provided one for that run. Users can turn a provided server off for themselves in `/mcp`; block it with `deniedMcpServers`.
- `allowedMcpServers`/`deniedMcpServers` also filter `--mcp-config` servers; "The `--strict-mcp-config` flag doesn't bypass either list."
- `managed-mcp.json` with `{"mcpServers": {}}` disables MCP (except servers that load under exclusive control).

## Authentication in CI (https://code.claude.com/docs/en/authentication.md)
- Precedence: (1) cloud provider creds when `CLAUDE_CODE_USE_BEDROCK`/`_VERTEX`/`_FOUNDRY` set; (2) `ANTHROPIC_AUTH_TOKEN` (Bearer, for LLM gateways); (3) `ANTHROPIC_API_KEY` (`X-Api-Key`; in `-p` "always used when present"); (4) `apiKeyHelper` output; (5) `CLAUDE_CODE_OAUTH_TOKEN`; (6) Anthropic profile / federation creds; (7) `/login` subscription OAuth.
- `claude setup-token` generates a one-year OAuth token for CI, printed not saved; requires a Pro, Max, Ultra, Team or Enterprise plan; can't fetch claude.ai connectors or establish Remote Control.
- `apiKeyHelper`: shell command whose output is sent as both `X-Api-Key` and `Authorization: Bearer`; cached 5 minutes by default (`CLAUDE_CODE_API_KEY_HELPER_TTL_MS`), rerun on 401/403. Scope: any file. (settings-reference.md)
- GitHub Action: secrets `ANTHROPIC_API_KEY` (input `anthropic_api_key`) or `CLAUDE_CODE_OAUTH_TOKEN` (input `claude_code_oauth_token`); `claude_args` passes any CLI argument, e.g. `--max-turns 5 --model ... --mcp-config ...`. (https://code.claude.com/docs/en/github-actions.md)

## Files API in detail (verified against live docs, Dec 2026)


Sources: F = https://platform.claude.com/docs/en/build-with-claude/files ; REF = https://platform.claude.com/docs/en/api/files ; PDF = https://platform.claude.com/docs/en/build-with-claude/pdf-support ; DR = https://platform.claude.com/docs/en/manage-claude/api-and-data-retention ; CE = https://platform.claude.com/docs/en/agents-and-tools/tool-use/code-execution-tool ; OV = https://platform.claude.com/docs/en/api/overview ; WS = https://platform.claude.com/docs/en/manage-claude/workspaces ; PC = https://platform.claude.com/docs/en/build-with-claude/prompt-caching ; FDY = https://platform.claude.com/docs/en/build-with-claude/claude-in-microsoft-foundry ; BR = https://platform.claude.com/docs/en/build-with-claude/claude-in-amazon-bedrock ; GM = https://platform.claude.com/docs/en/build-with-claude/claude-models-on-google-cloud/google-managed ; CIT = https://platform.claude.com/docs/en/build-with-claude/citations ; SK = https://platform.claude.com/docs/en/build-with-claude/skills-guide ; BATCH = https://platform.claude.com/docs/en/build-with-claude/batch-processing

## What it is, status, endpoints
- Purpose: "create-once, use-many-times": upload to Anthropic storage, get a `file_id`, reference it in Messages requests "without re-uploading content with each request"; download files created by skills or the code execution tool; list, retrieve metadata, delete. (F)
- Status: stable. "The Files API is out of beta and needs no beta header." The old header `files-api-2025-04-14` still works (optional migration) and keeps returning the beta response shapes (list `{data, has_more, first_id, last_id}`, `before_id`/`after_id` cursors, no `expires_at`). Without it: list `{data, next_page}`, `page` cursor or up to 100 `ids[]`; `before_id`/`after_id` return 400. SDK: stable `client.files`, beta `client.beta.files`. (F)
- Endpoints: `POST /v1/files` (multipart `file`, optional `expires_in_seconds`), `GET /v1/files` (list; `limit` default 20, max 1,000; newest first), `GET /v1/files/{file_id}` (metadata), `GET /v1/files/{file_id}/content` (download), `DELETE /v1/files/{file_id}`. (F, REF)
- File object: `id` (`file_...`), `type: "file"`, `filename`, `mime_type`, `size_bytes`, `created_at`, `downloadable`, `expires_at`. (F)
- Files are immutable: "cannot be modified or renamed after upload. To change a file's content, upload a new file and delete the old one." Deleted files cannot be recovered. (F)
- File-related API calls are limited to "approximately 500 requests per minute"; more via sales. (F)
- Available on every model (for a given file type, on all models that support that type). (F)

## How a file is referenced (block type per file type)
- PDF (`application/pdf`) and plain text (`text/plain`) -> `document` block, `"source": {"type": "file", "file_id": ...}`; optional `title`, `context`, `citations: {enabled: true}`. (F)
- Images `image/jpeg`, `image/png`, `image/gif`, `image/webp` -> `image` block with `source.type: "file"`. (F)
- Datasets and other formats -> `{"type": "container_upload", "file_id": ...}` for the code execution tool (must also include the code execution tool). Code execution can process CSV, Excel (.xlsx, .xls), JSON, XML, images, text files. (F, CE)
- .docx/.xlsx are NOT supported in `document` blocks: convert to text or PDF (docx with images -> PDF to keep image parsing and citations), or upload for code execution with `container_upload`. .csv/.md can be uploaded with explicit `text/plain` and used in a document block. (F, PDF)
- Mismatch of file type and block (e.g. image file in a document block) -> 400 "Invalid file type". (F)

## Limits and retention
- Max file size 500 MB (413 if exceeded); total storage 1 TB per organisation (400 `storage_quota_exceeded`). File name 1-255 chars, no `< > : " | ? * \ /` or control chars. (F, REF)
- A file larger than the context window fails in a Messages request with 400 (e.g. 500 MB text file). (F)
- Files "persist until you delete them with the `DELETE /v1/files/{file_id}` endpoint or they reach their `expires_at`". Optional `expires_in_seconds` at upload: 3,600 (1h) to 7,776,000 (90 days); set once, cannot be changed; `expires_at` is null without it. (F)
- After expiry: download returns 404 (`file_expired`), a Messages request referencing it "fails before inference", metadata stays readable and listed for up to 30 days; DELETE removes metadata at once. "Expiration is a lifecycle feature, not a guaranteed-deletion control": content may be retained for a limited period for safety review. (F, REF)
- After deletion: inaccessible through the API shortly after, "but they may persist in active Messages API calls and associated tool uses"; deleted per Anthropic's data retention policy. (F)
- Downloads: only files created by skills or the code execution tool (`"downloadable": true`). Downloading an uploaded file returns 400 (`file_not_downloadable`). Generated `file_id`s appear in the `bash_code_execution_tool_result` content; only files at the top level of `$OUTPUT_DIR` are captured. (F, CE)
- Skills that create documents (Excel, PowerPoint, PDF, Word) return `file_id`s; download them with the Files API. Skill inputs are uploaded via Files API and passed with `container_upload`. (SK)

## Billing
- Free: upload, download, list, metadata, delete. "File content used in Messages requests is priced as input tokens." (F)
- PDFs: ~1,500-3,000 text tokens per page plus each page image (at most 1,568 visual tokens); "no additional PDF fees". (PDF)
- Code execution: if files are included in the request, execution time is billed even if the tool is not called, because files are preloaded onto the container (min 5 minutes; 1,550 free hours per org per month, then $0.05/hour per container; free when used with web_search/web_fetch 20260209+). (CE)
- Caching: images and documents in user-turn `messages.content` can be cached (PC "What can be cached"); the docs do not single out file_id sources. Citation source documents can be cached; citations blocks themselves cannot. (PC) (inferred: caching is the lever to cut repeated input-token cost of a referenced file; the Files API itself saves upload bandwidth, not tokens.)

## Scope and access
- "Files are scoped to the workspace they were uploaded in. Any request in the same workspace can reference them." "Any API key with access to a workspace can access any files uploaded to that workspace." Files are "not scoped to an end user, conversation, or session". (F)
- Every service account, and every user whose org role allows API access, can use the Default Workspace, so keep files that must stay separate in their own workspace and use keys scoped to it. (F)
- Multitenant: "create a separate workspace for each tenant. The workspace is the isolation boundary for files". Up to 1,000 workspaces per org by default. (F)
- "Never accept `file_id` values from end users or other untrusted sources"; keep the user-to-file mapping in your application. (F)
- Requests can only access resources in their own workspace (Files, Message Batches, Skills are workspace-scoped). (WS) No sharing across workspaces or organisations is described (inferred from the scoping rule).
- Claude Platform on AWS: IAM policy naming a workspace ARN grants/denies it; `anthropic-workspace-id` header required on Files API requests. Google Cloud (Anthropic managed): an IAM role applies to every workspace in the Google Cloud project, so workspaces in one project don't limit who can read files. (F, WS)
- Code execution containers are workspace-scoped "like the Files API"; containers expire 30 days after creation. (CE)

## Compliance
- Files API: ZDR eligible "No", HIPAA eligible "No": "Files retained until explicitly deleted or they reach their configured expiration." Endpoint `/v1/files`. (F, DR)
- Under Legacy ZDR the API does not block non-eligible features: "Features marked 'No' for Legacy ZDR are fundamentally stateful: ... the Files API stores your files ... Using them is a choice to step outside your Legacy ZDR arrangement for that specific data." Under HIPAA readiness, requests using a "No" feature get a 400. (DR)
- PDF support is ZDR and HIPAA eligible, but "HIPAA eligibility applies to PDFs sent inline through the Messages API, not through the Files API." (DR)
- Code execution: not ZDR-eligible; container data (including uploaded files and outputs) retained up to 30 days; files code execution creates in the Files API persist until deleted. (CE)
- Audit: with the Compliance API on, its Activity Feed records `platform_file_uploaded`, `platform_file_content_downloaded`, `platform_file_deleted` (not list/metadata; nothing recorded while it was off). On CP on AWS use CloudTrail data events; on Google Cloud (Anthropic managed) Cloud Audit Logs Data Access logs. (F)

## Platform availability
- Files API (Messages API): Claude API, Claude Platform on AWS, Claude Models on Google Cloud (Anthropic managed), Microsoft Foundry (hosted on Anthropic). (F)
- With Managed Agents: Claude API, CP on AWS, Google Cloud (Anthropic managed); uploads mount read-only at `/mnt/session/uploads`; files written to `/mnt/session/outputs/` downloadable via Files API. (F)
- Not on Bedrock ("Input sources (URL sources for images and documents, Files API)" not supported). Not on Google Cloud (Google managed) ("The Files API and URL sources for images and documents" not supported). Not on Foundry hosted on Azure: Files API, code execution, Skills return `400 Bad Request` there. (BR, GM, FDY)
- PDFs on Bedrock and Google managed: base64 sources only; Foundry: "`file_id` sources need a Hosted on Anthropic deployment". (PDF)
- Foundry (any hosting) has no Message Batches API; Bedrock and Google managed have no Message Batches API either. (FDY, BR, FACTS)

## Interactions
- Request size: first-party Messages/Token Counting 128 MB, Message Batches 256 MB, Files API 500 MB, Sessions/Agents/Environments 32 MB; 413 `request_too_large`. Bedrock 20 MB, Google managed 30 MB, and CP on AWS, Google Cloud (Anthropic managed) and Foundry 32 MB for Messages/Token Counting. (OV)
- PDF: max 600 pages per request (100 when the context window is under 1M tokens); "Both limits are on the entire request payload"; Files API recommended "to keep request payloads small", but "Requests with large PDFs can also fail before reaching the page limit, even when using the Files API" (dense pages fill the context window). (PDF)
- Citations: documents can be supplied by `file_id` (PDF -> page_location, plain text -> char_location). (CIT)
- Batches: "Almost any request you can make to the Messages API can be included in a batch", including server tools such as code execution. The batch page does not explicitly mention file_id; it is not listed among unsupported params (stream, speed, fallbacks, max_tokens 0, async tools). (BATCH) Batches and Files are both not ZDR eligible. (DR)
- Token counting (`POST /v1/messages/count_tokens`) does not accept "`image` or `document` blocks with a `url` or `file` source"; "Send images and PDFs as base64 to count them." (https://platform.claude.com/docs/en/build-with-claude/token-counting)

## Keys and Foundry billing (context for scoping questions)
- Key types: personal key (acts as you; "works in one workspace or in the workspaces where your role allows API use"), service account key ("works in one workspace or in the workspaces where the service account's role allows API use"), legacy workspace key (works only in the workspace it was created in). (https://platform.claude.com/docs/en/manage-claude/api-keys)
- Foundry bills through the Azure Marketplace in Claude Consumption Units, "invoiced monthly in arrears on your Azure bill"; no CCU balance or commitment. Hosting is chosen per deployment: Hosted on Azure (Global Standard, US Data Zone Standard) or Hosted on Anthropic (Global Standard only). (FDY)

## Tool use in detail (verified against live docs, Dec 2026)


Sources (abbreviations used below):
- OV = https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview
- DT = https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools
- HT = https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls
- PT = https://platform.claude.com/docs/en/agents-and-tools/tool-use/parallel-tool-use
- TS = https://platform.claude.com/docs/en/agents-and-tools/tool-use/troubleshooting-tool-use
- SR = https://platform.claude.com/docs/en/build-with-claude/handling-stop-reasons
- ST = https://platform.claude.com/docs/en/agents-and-tools/tool-use/strict-tool-use
- SO = https://platform.claude.com/docs/en/build-with-claude/structured-outputs
- SV = https://platform.claude.com/docs/en/agents-and-tools/tool-use/server-tools
- WS = https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool
- WF = https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-fetch-tool
- CE = https://platform.claude.com/docs/en/agents-and-tools/tool-use/code-execution-tool
- TR = https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-reference
- TSS = https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-search-tool
- PTC = https://platform.claude.com/docs/en/agents-and-tools/tool-use/programmatic-tool-calling
- FG = https://platform.claude.com/docs/en/agents-and-tools/tool-use/fine-grained-tool-streaming
- TC = https://platform.claude.com/docs/en/agents-and-tools/tool-use/tool-use-with-prompt-caching
- MCP = https://platform.claude.com/docs/en/agents-and-tools/mcp-connector

## Definitions and where tools run
- Client tools (user-defined, plus Anthropic-schema client tools such as `bash`, `text_editor`, memory, computer use, browser use) run in your application: response has `stop_reason: "tool_use"` + `tool_use` blocks; you send back `tool_result`. Server tools (`web_search`, `web_fetch`, `code_execution`, `tool_search`, advisor, MCP connector) run on Anthropic's infrastructure. (OV, TR)
- Tool reference table: memory `memory_20250818`, bash `bash_20250124`, text editor `text_editor_20250728` (Claude 4+) / `text_editor_20250124`, computer use `computer_toolset_20260801` (GA, no beta header; successor to beta `computer_20251124` / `computer_20250124`), browser use `browser_toolset_20260801` — all **Client** execution. Web search `web_search_20260318`/`_20260209`/`_20250305`, web fetch `web_fetch_20260318`/`_20260309`/`_20260209`/`_20250910`, code execution `code_execution_20260521`/`_20260120`/`_20250825`, tool search regex/bm25 `_20251119`, MCP `mcp_toolset` (beta `mcp-client-2025-11-20`), advisor `advisor_20260301` (beta `advisor-tool-2026-03-01`) — **Server**. (TR)
- User-defined tool: `name` (regex `^[a-zA-Z0-9_-]{1,128}$`), `description`, `input_schema` (JSON Schema), optional `input_examples`. Optional properties on any tool: `cache_control`, `strict`, `defer_loading`, `allowed_callers`, `input_examples`, `eager_input_streaming` (user-defined tools only). (DT, TR)
- Two property combinations are rejected: `defer_loading: true` + `cache_control` on the same tool; and a user-defined tool with `strict: true` listing a code execution caller in `allowed_callers`. (TR)
- `input_examples` must validate against the schema (API usually returns 400 for an invalid one; may skip the check e.g. with `pattern`). ~100 tokens per flat example, ~200 for nested. Not available on server tools. (DT, TR)
- Descriptions are "by far the most important factor in tool performance"; aim for 3–4+ sentences. Consolidate related operations into fewer tools with an `action` parameter; namespace names by service (`github_list_prs`). (DT)
- A parameter asking for the model's thinking/step-by-step reasoning may cause a `reasoning_extraction` refusal; ask for a short explanation instead. (DT, SO)

## Token cost
- Tool use adds: the `tools` parameter (names, descriptions, schemas), `tool_use` and `tool_result` blocks, plus an automatic tool-use system prompt. Table (auto/none vs any/tool): Opus 5.5 286 / (blank); Opus 5 286 / 406; Opus 4.8 290 / 410; Opus 4.7 675 / 804; Opus 4.6 497 / 589; Sonnet 5.5 286 / (blank); Sonnet 5 354 / 474; Sonnet 4.6 497 / 589; Haiku 5.5 286 / 406; Haiku 4.5 496 / 588. With no `tools`, `none` adds 0. (OV)
- Server tools add usage-based charges: web search **$10 per 1,000 searches** plus tokens (search results count as input tokens in this and later turns; failed searches not billed). Web fetch has **no additional charges** beyond tokens. (WS, WF)
- Code execution: free when `web_search_20260209`+ or `web_fetch_20260209`+ is in the request; otherwise billed by execution time, minimum 5 minutes, **1,550 free hours/org/month**, then **$0.05 per hour per container**; files in the request are billed even if the tool isn't called. (CE)

## Response / result shape
- `tool_use` block: `id` (e.g. `toolu_...`), `name`, `input`. Computer/browser toolset member calls also carry `toolset_name` (`"computer"`/`"browser"`), and their `tool_result` must echo it. (HT)
- Loop: add response `content` unchanged as an `assistant` message; add a `user` message with one `tool_result` per `tool_use` (even if the tool failed); send with the same `tools`. (HT)
- `tool_result`: `tool_use_id`, optional `content` (string or blocks of `text`, `image`, `document`, `search_result`), optional `is_error`. Optional `status` for async tools (`"running"`). Empty result (no content) is allowed. (HT, PT)
- Ordering: tool_result must immediately follow the assistant tool_use message; tool_result blocks come FIRST in the user content; text before them = 400 ("tool_use ids were found without tool_result blocks immediately after"). Text after them is "correct when the assistant turn calls only client tools". (HT, TS)
- But: SR "Empty responses with end_turn" lists "Adding text blocks immediately after tool results" as a common cause; best practice "Never add text blocks immediately after tool results". (SR)
- Parallel: all results in ONE user message; separate user messages per result "teaches" Claude to avoid parallel calls. Execution order is your choice. A call you don't run still gets a `tool_result` with `is_error: true` (e.g. "Not executed: the preceding write_file call failed."). Computer/browser batch actions must run sequentially and stop at first failure. (PT)
- `is_error: true` for client-tool failure or invalid call; Claude may retry, so cap retries. Write instructive error messages ("Rate limit exceeded. Retry after 60 seconds."). For invalid calls in development, the best fix is better `description`; `strict: true` eliminates invalid calls. (HT)
- Server tool errors: you don't send `is_error`; the API returns the error inside the tool's result block (HTTP 200). (HT)
- Untrusted content belongs inside `tool_result` blocks, not `system` or plain user text. Conversely, your own instructions placed inside tool_result content may be flagged as prompt injection; move them to a user turn after the tool_result or a mid-conversation system message. (HT, TS)
- If `max_tokens` truncates a `tool_use` block, retry with higher `max_tokens`. (SR)
- Thinking blocks in the latest assistant message cannot be modified when continuing after a tool call (400). (TS)
- JSON escaping differs between model versions: parse with `json.loads()`/`JSON.parse()`, never raw string match. (TS)

## tool_choice and parallel control
- Options: `auto` (default with tools), `any` (must use one of the tools), `tool` (named tool), `none` (default with no tools). (DT)
- `any`/`tool`: response starts with the tool call; no text before it, and it **skips thinking** (no `thinking` block) on every model that accepts forced tool use. For text + a specific tool, use `auto` and an instruction in the user message. (DT)
- Manual extended thinking (`thinking: {type: "enabled"}`): `any`/`tool` error; adaptive thinking doesn't block forced use. (DT)
- **Claude Fable 5.2, Mythos 5.2, Opus 5.5, Sonnet 5.5, Fable 5.1, Mythos 5.1: `any` and `tool` return a 400** ("Forced tool use not supported"). Use `auto` + strict tool use, or structured outputs for a fixed JSON shape; `none` also works. (DT, PT) Opus 5, Sonnet 5, Haiku 5.5 accept forced use (token table shows any/tool counts for them). (OV)
- On models that support forcing: `tool_choice: {"type": "any"}` + `strict: true` guarantees a call AND schema-valid input. (DT)
- `disable_parallel_tool_use: true` goes inside `tool_choice` (not top-level). With `auto`: at most one tool per response (plain text still possible). With `any`/`tool`: exactly one. (PT)
- `disable_parallel_tool_use` "seems ignored" if set too late: set it on the request that returns `tool_use`. (TS)
- Changing `tool_choice` or `disable_parallel_tool_use` invalidates the messages cache (tools and system stay cached). Modifying tool definitions invalidates everything. Toggling web search/web fetch invalidates system + messages. (TC, DT)

## Strict tool use and structured outputs
- `strict: true` top-level on a tool definition: grammar-constrained sampling; guarantees `input` follows `input_schema` and `name` is valid. Available on every model, all platforms, stable. (ST)
- Not accepted on `computer_toolset_20260801` / `browser_toolset_20260801`, nor `mcp_toolset`. (ST, TR)
- JSON outputs = `output_config.format` with `type: "json_schema"`; JSON arrives in the response's text block. Strict tool use controls how Claude calls tools; JSON outputs control what Claude says; they can be combined. Old `output_format` is deprecated (needs `structured-outputs-2025-11-13` header or 400). (SO)
- Schema limits (both features): `additionalProperties` must be `false`; no numeric constraints (`minimum`, `maximum`, `multipleOf`), no `minLength`/`maxLength`, array `minItems` only 0 or 1; no `oneOf` (use `anyOf`), no `not`, no external `$ref`; regex without backreferences, lookaround, `\b`. Unsupported features = 400. SDK helpers move unsupported constraints into descriptions and validate client-side. (SO)
- Complexity limits per request: **20 strict tools**, **24 optional parameters** total across all strict schemas, **16 union-type parameters**; "Schema is too complex for compilation" 400; 180 s compile timeout. Tip: mark only critical tools strict. (SO)
- Grammars cached 24h from last use; first use adds latency; changing schema structure or (with tool use) the tool set invalidates; changing only `name`/`description` does not. Changing `output_config.format` invalidates the prompt cache. (SO)
- Enum/const capitalisation not guaranteed; required properties appear before optional ones in output. `stop_reason: "refusal"` or `"max_tokens"` can produce non-conforming output. (SO)
- Incompatible with citations (400 with `output_config.format`) and with prefilling. Works with Batches, token counting, streaming. (SO)
- ZDR: qualified-eligible (excludes Covered Models); only the schema is cached up to 24h. HIPAA eligible, but **PHI must not be in schema definitions** (property names, `enum`, `const`, `pattern`). (ST, SO)

## Server tools
- `server_tool_use` block, id prefix `srvtoolu_`; result block (e.g. `web_search_tool_result`) paired by `tool_use_id`. Never send a `tool_result` for a `srvtoolu_` id. (SV, TSS)
- `pause_turn`: server-side loop hit its iteration limit (default 10 per request). Continue by sending the content back unchanged as an assistant message, same tools, **no new user message**; send back the `container` id if present (else new container, files lost). Keep every paused response in `messages`. When Claude stops to call a tool you run, stop reason is `tool_use`, never `pause_turn`. (SR, SV)
- Mixed turn (server tool + client tool in same parallel group): API does **not** run the server tool, returns `stop_reason: "tool_use"` with a `server_tool_use` block lacking a result. Reply with a user message containing **only** tool_result blocks for the client calls, same `tools` array. Text after the results → 400 "was found without a corresponding `web_search_tool_result` block"; dropping the server tool from `tools` → 400 "but no `web_search` tool was provided". Next response starts with the server tool's result block. Same for `mcp_tool_use`. (SV, SR)
- Web search errors: HTTP 200 with `web_search_tool_result_error` content and `error_code`: `too_many_requests`, `invalid_tool_input`, `max_uses_exceeded`, `query_too_long`, `request_too_large`, `unavailable`. No results = empty list, not error. Web search disabled by admin in Console → 400 instead. (WS)
- Web search `max_uses` caps searches per turn; failed searches count. Citations always on (`cited_text` up to 150 chars; doesn't count toward tokens). `encrypted_content` must be passed back unchanged or 400. (WS)
- Web fetch: can only fetch URLs that appeared earlier in user messages, client tool results, or prior web search/fetch results — not URLs only in Claude's output, the system prompt, or code execution/MCP/tool search results. `url_sources` can exclude sources. Citations optional (off by default). `max_content_tokens` truncates. Error codes include `url_not_allowed`, `url_not_in_prior_context`, `url_not_accessible`, `max_uses_exceeded`. No default `max_uses` limit. (WF)
- `allowed_domains` or `blocked_domains`, not both (400). No scheme; subdomains included; no wildcard in domain. Request-level allowed list must be a subset of org-level Console list. (SV)
- `_20260209`+ web tools use dynamic filtering (code execution) and default `allowed_callers` to `["code_execution_20260120"]`; not ZDR-eligible by default; set `allowed_callers: ["direct"]` to disable dynamic filtering for ZDR. Basic `web_search_20250305` / `web_fetch_20250910` are ZDR-eligible. (SV)
- Web search platforms: Claude API, Claude Platform on AWS, Google Cloud (Anthropic managed), Foundry hosted on Anthropic; Google Cloud (Google managed) and Foundry on Azure basic `web_search_20250305` only. Bedrock not listed. Web fetch: Claude API, Claude Platform on AWS, Google Cloud (Anthropic managed), Foundry (Azure: only `web_fetch_20250910`). (WS, WF)
- Code execution: Claude API, Claude Platform on AWS, Google Cloud (Anthropic managed), Foundry hosted on Anthropic. **Not ZDR or HIPAA eligible** (container data up to 30 days). Containers expire 30 days after creation; checkpointed after ~5 min idle. (CE)
- Server tool results auto-cached with a 5-minute breakpoint when the request already has a `cache_control` marker. (TC)

## Tool search / defer_loading
- `tool_search_tool_regex_20251119` (Python `re.search` patterns, max 200 chars) / `tool_search_tool_bm25_20251119` (natural language, max 500 chars). Undated aliases exist. (TSS, TR)
- Send every tool's full definition on every request; `defer_loading: true` keeps it out of context until search returns a `tool_reference`. At least one tool must be non-deferred (normally the search tool); all deferred → 400. Never defer the search tool. Keep 3–5 most-used tools loaded. Up to 5 results by default (`limit` 1–10,000). Max 10,000 deferred tools. (TSS)
- Deferred tools are excluded from the prompt prefix, so discovering one preserves the prompt cache; strict grammar builds from the full tool list. Adding a tool mid-conversation by prepending it to `tools` breaks the cache — declare it deferred from the start instead. A deferred tool can't carry `cache_control` (400). (TSS, TC, TS)
- Use when 10+ tools, >10k tokens of definitions, accuracy degrades (30–50 tools), MCP aggregation 200+ tools. Not separately metered. Not available in Managed Agents. ZDR eligible but **HIPAA not eligible**. Bedrock (bedrock-runtime): InvokeModel only, not Converse. (TSS)
- For MCP connector tools set `defer_loading` on the `mcp_toolset` `default_config` or per tool in `configs`. Custom client-side search: return `tool_reference` blocks in a normal `tool_result`. (TSS)

## Programmatic tool calling (PTC)
- Requires `code_execution_20260120`+; mark tools with `allowed_callers: ["code_execution_20260120"]` (`"direct"` is the default). Claude writes Python that calls tools as async functions; each call pauses execution and returns a `tool_use` with a `caller` field naming the code execution block. Intermediate results don't enter Claude's context; only final code output does, and programmatic tool results don't count toward token usage. (PTC)
- Reply rules: user message with **only** `tool_result` blocks (no text even after); content must be string/text (no images/documents); pass the `container` id (required) and same `tools`. Pending call times out after ~4 min (`TimeoutError` inside the code). (PTC)
- Incompatible: `strict: true` tools; forcing via `tool_choice` (400 if tool_choice names a tool without `"direct"`); `disable_parallel_tool_use: true`; MCP connector tools; computer/browser toolsets; recursive `$ref` schemas. (PTC)
- `allowed_callers` is not a security boundary. Platforms: Claude API, Claude Platform on AWS, Google Cloud (Anthropic managed), Foundry (hosted on Anthropic). Not ZDR-eligible. Haiku 4.5 doesn't support PTC. Weak fit for strictly sequential workflows (τ²-bench ~8% more cost). (PTC)

## Fine-grained streaming
- Per-tool `eager_input_streaming: true` (user-defined tools only) with streaming on: no server-side buffering/validation, so input may be partial or invalid JSON; replaces the `fine-grained-tool-streaming-2025-05-14` header (explicit `false` overrides the header). Return unparseable input as a `tool_result` with `is_error: true`. Available on all platforms, ZDR and HIPAA eligible. Toolsets don't accept the header. (FG, TR)

## MCP connector
- Beta (`mcp-client-2025-11-20`; `mcp-client-2026-09-15` adds tool-list pinning). Public HTTP server (Streamable HTTP or SSE); local STDIO cannot connect. `mcp_toolset` in `tools` with `default_config`/`configs` (`enabled`, `defer_loading`). Blocks `mcp_tool_use` / `mcp_tool_result` (with `is_error`). Platforms: Claude API, Claude Platform on AWS, Google Cloud (Anthropic managed), Foundry — all beta. MCP tools can't be called programmatically. (MCP, PTC)

## Hosting surfaces in detail (verified against live docs, Dec 2026)


Sources (abbreviated below):
- [CPAWS] https://platform.claude.com/docs/en/build-with-claude/claude-platform-on-aws
- [BRM] https://platform.claude.com/docs/en/build-with-claude/claude-in-amazon-bedrock (bedrock-mantle)
- [BRR] https://platform.claude.com/docs/en/build-with-claude/claude-on-amazon-bedrock-legacy (bedrock-runtime)
- [MAB] https://platform.claude.com/docs/en/managed-agents/amazon-bedrock
- [GCO] https://platform.claude.com/docs/en/build-with-claude/claude-models-on-google-cloud/overview
- [GCA] https://platform.claude.com/docs/en/build-with-claude/claude-models-on-google-cloud/anthropic-managed
- [GCG] https://platform.claude.com/docs/en/build-with-claude/claude-models-on-google-cloud/google-managed
- [FDY] https://platform.claude.com/docs/en/build-with-claude/claude-in-microsoft-foundry
- [RES] https://platform.claude.com/docs/en/manage-claude/data-residency
- [PRC] https://platform.claude.com/docs/en/about-claude/pricing
- [PC] https://platform.claude.com/docs/en/build-with-claude/prompt-caching
- [FAST] https://platform.claude.com/docs/en/build-with-claude/fast-mode
- [ADM] https://platform.claude.com/docs/en/manage-claude/admin-api (section "Cloud platforms")
- Feature pages' `supportedPlatforms` front matter: web-search-tool, web-fetch-tool, code-execution-tool, files, batch-processing, mcp-connector, citations, structured-outputs, skills-guide

## Who operates, who bills, who processes data

- Claude Platform on AWS: "Anthropic operates Claude Platform on AWS. AWS provides the authentication layer (SigV4 or API key), IAM-based access control, and billing integration through AWS Marketplace." "Anthropic is the data processor for inference inputs and outputs." Rate limits "Managed by Anthropic". [CPAWS]
- CP on AWS uses "a separate capacity pool from both the first-party Claude API and Amazon Bedrock. You can run workloads on more than one platform and fail over between them." PrivateLink supported (endpoint service `com.amazonaws.{region}.aws-external-anthropic`). [CPAWS]
- "When to choose Bedrock: Some organizations in regulated industries require FedRAMP High or need AWS to be the sole data processor. These organizations should use Claude in Amazon Bedrock." [CPAWS]
- Bedrock: AWS operates; "zero operator access: Anthropic personnel have no access to the inference infrastructure"; billing "AWS (native service)"; "Amazon Bedrock governs data handling". [BRM], [CPAWS]
- CP on AWS billing: AWS Marketplace, Claude Consumption Units (CCUs), $0.01 per CCU, metered hourly, invoiced monthly in arrears; "CCUs are not prepaid credits. There is no CCU balance or commitment." Discounts "Applied as fewer CCUs metered". [CPAWS], [PRC]
- Migrating Bedrock to CP on AWS, "What stays the same": SigV4 auth, "AWS as the invoicing party. The billing channel changes from native AWS service to AWS Marketplace", and "AWS commitment retirement". [CPAWS]
- "Negotiated discounts and AWS Marketplace private offers don't transfer automatically between Bedrock and Claude Platform on AWS." Discounts "cannot be applied retroactively to usage incurred before your private offer is accepted." [CPAWS], [PRC]
- CP on AWS sign-up provisions a NEW Anthropic organization; existing orgs can't be converted; API keys, workspaces and Console settings don't carry over. [CPAWS]
- Google Cloud (Anthropic managed): "Anthropic operates the Claude API"; bills through Google Cloud Marketplace in CCUs ($0.01); "Anthropic doesn't send a separate invoice." "If you have a Google Cloud spend commitment, usage counts toward it the way other Marketplace purchases do." Anthropic is the data processor; creates a new Anthropic organization per Google Cloud project. [GCA], [GCO]
- Google Cloud (Google managed, i.e. Vertex / "Agent Platform"): "Google operates Claude models as part of Google Cloud's Agent Platform"; billed by Google Cloud "as Agent Platform usage"; no Anthropic organization; rate limits managed by Google Cloud; "Google Cloud governs data handling". [GCO], [GCG]
- Foundry: billed through Azure Marketplace in CCUs, "no CCU balance or commitment". Two hosting options: "Hosted on Azure" = "Anthropic-operated service running on Azure infrastructure"; "Hosted on Anthropic" = "Anthropic-operated service running on Anthropic infrastructure". Hosted on Azure stores retained content on Azure; operational data outside Azure. "Anthropic acts as an independent processor for Microsoft." [FDY]
- Data retention: CP on AWS and GC Anthropic managed follow the Claude API retention policy; ZDR "available on request" via the Anthropic account rep. "A ZDR arrangement on another Anthropic organization doesn't carry over" (GCA). On Bedrock "Anthropic's ZDR program does not apply there" (AWS is processor). [CPAWS], [GCA]

## Identity and auth

- CP on AWS: SigV4 (primary) or a CP-on-AWS API key generated in the AWS Console (`ANTHROPIC_AWS_API_KEY`); keys from the standard Claude Console "don't work". Needs `aws-external-anthropic:CreateInference` on the workspace plus `sts:GetWebIdentityToken` and `sts:TagGetWebIdentityToken`; API-key use also needs `aws-external-anthropic:CallWithBearerToken`. Outbound web identity federation must be enabled once per account (`aws iam enable-outbound-web-identity-federation`), "disabled by default". OAuth not supported. [CPAWS]
- CP on AWS Console sign-in federated through IAM (`aws-external-anthropic:AssumeConsole`), roles Admin or Developer; no Members page ("AWS IAM manages access"); workspace member management not available, IAM policies on workspace ARNs control access. [CPAWS]
- Bedrock (mantle): Bedrock service role (recommended), IAM assumed roles (12-hour max session, `bedrock-mantle:CreateInference`), or bearer tokens (Amazon Bedrock API key, least preferred; `AWS_BEARER_TOKEN_BEDROCK`). [BRM]
- GC Anthropic managed: Google OAuth 2.0 access token (`cloud-platform` scope); IAM roles `roles/claude.viewer`, `roles/claude.user`, `roles/claude.admin` granted on the project ("a role applies to every workspace in that project"; for separate team access, give each team its own project). Not supported: "API keys, including Admin API keys". Only `roles/claude.admin` opens the Claude Console. [GCA]
- GC Google managed: IAM role with `aiplatform.endpoints.predict`, e.g. `roles/aiplatform.user`; ADC. [GCG]
- Foundry: API key or Microsoft Entra ID token; "For Claude Mythos models, use Entra ID tokens"; Azure RBAC role such as Foundry User or Cognitive Services User. [FDY]

## Audit logs and monitoring

- CP on AWS: CloudTrail captures requests through the AWS gateway; workspace, key, compliance etc. are Management events by default; "Inference, batch, file, skill, model ... and Claude Managed Agents operations ... are classified as Data events. Data events require explicit data event logging configuration, which incurs additional CloudTrail charges." Console pages that reach Anthropic directly (Usage, Cost, Logs...) are not captured. [CPAWS]
- Bedrock (mantle): logs to CloudWatch and CloudTrail. Bedrock runtime: invocation logging service logs prompts and completions. [BRM], [BRR]
- GC Anthropic managed: Cloud Audit Logs under `claude.googleapis.com`; most routes (messages, batches, files...) are Data Access logs, "off by default"; Admin Activity logs always on; Console changes need the Compliance API Activity Feed. [GCA]
- GC Google managed: Agent Platform request-response logging. Foundry: Azure Monitor, Log Analytics, Cost Management; no Anthropic rate-limit headers in responses. [GCG], [FDY]

## Feature availability (from platform pages and feature-page front matter)

- CP on AWS: "full feature parity with the first-party Claude API" except: parts of the Admin API, workspace member management, Claude Code workspace and Claude Code Analytics API, OAuth, fast mode, OpenAI-compatible endpoints, MCP tunnels (public MCP servers only), linked billing, workload authorization grants. Has Agent Skills, code execution, batches, all prompt caching (5m, 1h, automatic), Files API, CMEK (AWS KMS only), Compliance API, Managed Agents (sessions need reauth after 6h autonomous; self-hosted sandboxes can't attach memory stores). New models "typically launch ... the same day". [CPAWS]
- Bedrock mantle "Features not supported": "Input sources (URL sources for images and documents, Files API)", "Server-side tools (code execution, web search, web fetch, advisor)", "Agent infrastructure (Agent Skills, MCP connector, programmatic tool calling)", "API endpoints (Message Batches, Models, Admin, Compliance, Usage and Cost)", server-side fallback. Supported: prompt caching, thinking, tool use (bash, browser, computer, memory, text editor), citations, structured outputs. Managed Agents: available (beta) "with its own client and setup", "where AWS operates and bills it", in listed regions only. [BRM], [MAB]
- Bedrock runtime: same gaps plus "Claude Managed Agents" and "Automatic prompt caching (the top-level cache_control field; use explicit cache breakpoints instead)". Payload limit 20 MB. [BRR]
- GC Anthropic managed: Messages API, Models API, Agent Skills, Batches, code execution, Files API, MCP connector (beta), fast mode, web search/fetch with dynamic filtering, all caching incl. 1h, data residency, Managed Agents, workspaces, Usage and Cost Analytics API, CMEK (Google Cloud KMS), ZDR on request, HIPAA. Not: API keys, MCP tunnels, linked billing, workload authorization grants. [GCA]
- GC Google managed supported: Messages API, prompt caching, thinking, tools incl. web search (basic `web_search_20250305` only, no dynamic filtering), citations, structured outputs, fast mode on supported models. Not supported: Files API and URL sources, code execution, web fetch, advisor, Agent Skills, MCP connector, programmatic tool calling, Message Batches, Models, Admin, Compliance, Usage and Cost APIs, Managed Agents, server-side fallback. Payload limit 30 MB. [GCG], web-search-tool
- Foundry, any hosting, not supported: Admin API, advisor tool, Managed Agents, Compliance API, Models API, Message Batches API, server-side fallback, user profile endpoints. Hosted on Azure additionally lacks code execution, web search/fetch versions later than `web_search_20250305`/`web_fetch_20250910`, Agent Skills, programmatic tool calling, Files API ("return a 400 Bad Request error by design"). MCP connector: beta on Foundry (no hosting qualifier). [FDY], mcp-connector
- Feature front matter: Files API = Claude API, CP on AWS, GC Anthropic managed, Foundry (hosted on Anthropic). Batches = Claude API, CP on AWS, GC Anthropic managed only. Code execution = Claude API, CP on AWS, GC Anthropic managed, Foundry (hosted on Anthropic). Web fetch = Claude API, CP on AWS, GC Anthropic managed, Foundry (Azure: basic only). Skills = same as code execution (Foundry: version download endpoint unsupported). Citations and structured outputs = all seven platform entries incl. both Bedrock endpoints and Google managed.
- Prompt caching supported on every platform; "The 1-hour duration is available on every platform that supports prompt caching." Automatic caching "available on every platform except Amazon Bedrock (bedrock-runtime)". [PC]
- Fast mode (Messages API): Opus 5.5 on Claude API and GC Anthropic managed; Foundry hosted on Azure via its own `-fast` model ID deployment (omit `speed`); Fable 5.2 / Mythos 5.2 on Claude API, GC Anthropic managed, GC Google managed, Foundry hosted on Anthropic; Opus 5 research preview on Claude API only (beta `fast-mode-2026-02-01`). Not on CP on AWS, not on Bedrock. Managed Agents fast mode: Opus 5.5 on Claude API and GC Anthropic managed. [FAST]
- Admin API on CP on AWS: only workspace endpoints, external key endpoints, telemetry destinations, compliance settings, Usage and Cost Analytics (beta). On GC Anthropic managed: workspaces, external keys, Usage and Cost Analytics (beta), legacy usage endpoint only, Rate Limits API reads. [ADM]

## Data residency, regions, cache isolation

- `inference_geo` ("global" default, "us") is available on the Claude API, CP on AWS and GC Anthropic managed; Claude 4.6+ only (400 on earlier). On GC Google managed and Bedrock "the inference region is determined by the endpoint URL or inference profile, so inference_geo is not applicable." Foundry: not applicable; Hosted-on-Azure deployments use US Data Zone Standard. [RES]
- Price: "us" = 1.1x on all token categories (input, output, cache writes, cache reads) on Claude API, CP on AWS, GC Anthropic managed; Foundry US Data Zone Standard = same 1.1x; Bedrock and GC Google managed "have their own regional pricing". Rate limits shared across geos. Works with Batches. [RES], [PRC]
- CP on AWS: "The AWS region your workspace is bound to controls which gateway endpoint you call and where AWS-side resources (IAM, CloudTrail, billing) are scoped. It does not pin where model inference runs." Workspace bound to one region; workspace geo not configurable. `allowed_inference_geos` / `default_inference_geo` available. [CPAWS], [RES]
- GC Anthropic managed: location stays `global` ("The location is separate from where inference runs"); for US-only set `inference_geo: "us"` per request; workspace inference-geo settings read-only (all geos allowed, default global); workspace geo "us", not configurable. [GCA], [RES]
- Bedrock: global endpoint (no premium) vs regional / geography inference profiles `us`, `eu`, `jp`, `au` with "a 10 percent pricing premium over global endpoints" on Claude 4.5+. Runtime model IDs: `global.anthropic.claude-opus-5-5` etc.; base ID with no prefix fails with 400 in most regions. Fable 5.x / Mythos 5.x take only `global` and `us` prefixes (no eu). Fable 5.2 and Mythos 5.2 are on bedrock-runtime only, not mantle. Mantle model IDs `anthropic.claude-opus-5-5` (no date). Default quota 2M input TPM (up to 5M input / 500k output TPM without Anthropic approval). [BRM], [BRR]
- GC Google managed: global (`aiplatform.googleapis.com`), multi-region `us`/`eu` (`aiplatform.{us|eu}.rep.googleapis.com`), regional (`{region}-aiplatform.googleapis.com`). Multi-region and regional cost 10% more (Claude 4.5+). "Regional endpoints serve Claude Sonnet 4.6 and earlier models only. For newer models, use a global or multi-region endpoint." Provisioned throughput needs a regional endpoint. [GCG]
- Foundry: Global Standard and US Data Zone Standard (Hosted on Azure only); Hosted on Anthropic = Global Standard only. Some models (Fable, Mythos, Opus 4.7/4.6, Sonnet 4.6) are Hosted on Anthropic only. [FDY]
- Cache isolation: "On the Claude API, Claude Platform on AWS, and Microsoft Foundry, caches are also isolated between workspaces... On Claude Models on Google Cloud (Google managed) and Amazon Bedrock, caches are isolated by organization only." (GC Anthropic managed not named in that rule.) [PC]

## Model IDs and release cadence

- Claude API, CP on AWS, GC Anthropic managed: same IDs (`claude-opus-5-5`). CP on AWS: "no Bedrock-style ARNs or anthropic. prefixes"; follows the Claude API lifecycle. GC Anthropic managed follows Claude API lifecycle; pre-4.6 IDs keep the hyphenated date (`claude-haiku-4-5-20251001`). [CPAWS], [GCA]
- GC Google managed: 4.6+ use Claude API IDs; earlier use `@date` (`claude-haiku-4-5@20251001`); `model` in the URL; "Google sets the lifecycle dates ... can differ from the Claude API schedule"; models differ by region. [GCG], [GCO]
- Bedrock: "Follows the Amazon Bedrock release schedule"; partner sets lifecycle dates. CP on AWS: "Typically same-day as Claude API". [CPAWS], [BRR]
- Foundry: `model` = deployment name (defaults to model ID, can be customised, can't be renamed); "Microsoft Foundry follows the Claude API lifecycle schedule." [FDY]

## Discrepancies found

- FACTS.md surface table, Google Cloud (Anthropic managed) "Residency: Global only" is wrong: GC Anthropic managed supports `inference_geo: "us"` per request at 1.1x [RES], [GCA]. Only the client *location* must stay `global`.
- FACTS.md Bedrock bullet "The legacy runtime also lacks web search" implies mantle has web search; [BRM] lists web search as not supported on bedrock-mantle too.
- FACTS.md table "Bedrock Auth: ... SigV4 on the legacy runtime" is incomplete: mantle also uses SigV4 (IAM assumed roles sign requests) [CPAWS comparison table: "AWS IAM (SigV4) or Amazon Bedrock API key" for both].
- FACTS.md table "Foundry Operated by: Azure-hosted or Hosted on Anthropic" should say both are Anthropic-operated; Hosted on Azure runs on Azure infrastructure [FDY].
- Local skill file platform-availability.md says Managed Agents on Bedrock "No"; live docs say beta on Bedrock with its own client [BRM], [MAB]. Its Vertex fast mode "unconfirmed" is now settled: Fable 5.2 / Mythos 5.2 only [FAST].
- The local claude-api SKILL.md path in the brief does not exist in this environment (only language folders and shared/).
