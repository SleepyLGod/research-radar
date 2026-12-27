# Provider Configuration

ResearchRadar separates provider setup from task routing. This keeps vendor support small and
predictable: add a provider instance once, then route selected tasks to it.

## Concepts

- Provider instance: a named backend such as `deepseek`, `kimi`, `qwen`, `local-llama`, or
  `claude-code`.
- Provider kind: the wire format used by that backend, such as `openai_compatible`,
  `anthropic_messages`, `codex_cli`, `claude_code_cli`, or `local`.
- Task route: the model used for a task, for example `deep_reading -> deepseek/deepseek-flash`.

The default path remains DeepSeek reader plus Codex verifier. Extra vendors should be configured in
local `config.yaml`, not added to the public `config.example.yaml`.

## Three-Step Provider Setup

1. Define a provider instance in local `config.yaml`.
2. Store the provider secret with `secrets set-named`.
3. Run `provider probe`, then route a task to that provider.

Inspect configured providers without printing secret values:

```bash
uv run research-radar provider list --config config.yaml
```

Inspect the resolved task routes before running a paper or daily job:

```bash
uv run research-radar provider routes --config config.yaml --mode daily
```

## Secrets

Use Keychain for daily runs:

```bash
uv run research-radar secrets set-named kimi.api_key
uv run research-radar secrets status --name kimi.api_key
```

For temporary `.env` experiments, arbitrary named secrets use this form:

```bash
RESEARCH_RADAR_SECRET_KIMI_API_KEY=...
RESEARCH_RADAR_SECRET_QWEN_API_KEY=...
```

Existing shorthand variables such as `DEEPSEEK_API_KEY`, `XIAOMI_API_KEY`, `OPENAI_API_KEY`, and
`WEB_SEARCH_API_KEY` still work.

## OpenAI-Compatible APIs

Use `openai_compatible` for providers that expose Chat Completions compatible endpoints: OpenAI,
DeepSeek, Xiaomi, Kimi, Qwen, Minimax, and many local servers or gateways.

```yaml
model_providers:
  kimi:
    kind: openai_compatible
    base_url: https://<provider-host>/v1/chat/completions
    api_key_secret: kimi.api_key

models:
  task_routes:
    deep_reading:
      provider: kimi
      model: <provider-model-id>
```

Kimi, Qwen, Minimax, and similar vendors fit this template when they expose an OpenAI-compatible
endpoint. Use the vendor's current model id and endpoint from their own dashboard or docs.

OpenAI-compatible providers may also declare explicit thinking controls when their endpoint supports
the same request fields:

```yaml
model_providers:
  deepseek:
    kind: openai_compatible
    base_url: https://api.deepseek.com/chat/completions
    api_key_secret: deepseek.api_key
    thinking: enabled
    reasoning_effort: high
```

`thinking` accepts `enabled` or `disabled`. The configuration layer accepts the common
OpenAI-compatible `reasoning_effort` values `none`, `minimal`, `low`, `medium`, `high`, `xhigh`, and
`max`; each endpoint may support only a subset. Leave both fields unset unless the provider documents
them. Configured values are included in provider diagnostics and model-cache identity.

### Optional Streaming

The shared OpenAI-compatible provider can opt into Chat Completions SSE responses:

```yaml
model_providers:
  long-reader:
    kind: openai_compatible
    base_url: https://<provider-host>/v1/chat/completions
    api_key_secret: long-reader.api_key
    stream: true
```

`stream` must be a boolean and is only valid for `openai_compatible`. It defaults to `false`;
omitting it and setting it to `false` send the same non-streaming request and share a cache identity.
The separate endpoint-isolation change applies to both: old cache entries without the endpoint
digest will miss and may require a new paid request on a later authorized run. No built-in
provider or task route has been switched. Enable it only for an endpoint that supports this SSE
format; the published installation packages have not been updated by this source change.

Streaming changes reception, not research: the provider assembles one final answer and passes it
through the existing completion validator and reader. A terminal choice with normal `stop` and a
`[DONE]` event are required for success. Split UTF-8, LF/CRLF/CR framing, comments and multiline data
events are supported. Reasoning deltas are ignored, not appended to the answer or persisted.
An event or final answer exceeding 1,048,576 characters is rejected as a safety limit.

Incomplete framing, invalid events, output exhaustion, refusals and tool calls are failures, not
cacheable answers. There is no automatic non-streaming fallback, additional JSON repair or new
retry loop. Existing transient disconnect handling still allows at most one retry with the original
remaining time; HTTP errors such as 504, stream-contract errors and timeouts are not retried.
The reader's pre-existing JSON-repair policy for complete answers remains unchanged.
Request headers and streamed reads share the same deadline. Cancellation is checked before/after
reads and during retry backoff; blocked socket reads still rely on their timeout and the existing
App/scheduler process-group cancellation. No background thread or polling service is added.

Successful streaming responses use a distinct `stream=true` cache identity, so they cannot be
confused with an old non-streaming cache hit. Enabling the option can therefore require a new model
request on a later authorized run. Old cache files are retained. Only complete final answers enter
the existing cache; stream fragments, reasoning and stream-response body excerpts are not logged.
HTTP status, allowlisted redacted headers, elapsed time and attempt counts remain available.
For an SSE `error` event, the provider additionally retains only scalar `code`, `type`,
`param` and a redacted error `message`. Identifier strings are limited to 128 characters;
message text is limited to 500 characters after redaction. Nested payloads, reasoning fields,
answer deltas and serialized model/request envelopes are not copied. The current request's
API key and an echoed request URL are removed before truncation; control characters are not
retained as active terminal controls. This is not a raw stream/body excerpt.

`provider_error_kind` uses exact structured codes only: `invalid_json_schema` is
`schema_rejected` only when the actual request asks for a JSON schema; `invalid_api_key`,
`rate_limit_exceeded`, `insufficient_quota` and `server_error` are reported as authentication,
rate-limit, quota and service errors respectively. Missing/unrecognized codes remain
`unclassified`; HTTP-like numbers, English wording, `type` or `param` alone do not establish
schema rejection. These are provider-reported categories, not independently proved causes or
proof of constrained generation. They do not change retry, cache or publication decisions.
Non-streaming responses also require valid UTF-8 and decodable JSON. Invalid encoding and excessive
JSON nesting produce standard provider failures, without retry, caching or reader repair. Incomplete
HTTP bodies retain only byte counts and a coarse failure classification, never a body excerpt.
Failure diagnostics identify the hostname, without including URL usernames or passwords.

There is no new App control, wire command or token-by-token UI. Offline acceptance covers the
shared provider through the reader/verifier to a public draft. Real endpoint compatibility and
the revised reader prompt's quality still need separately authorized live acceptance.
A complete response is not proof of factual accuracy or a good research explanation. This layer
does not change reader/verifier prompts or make different models equivalent in research quality.

Probe before routing research work:

```bash
uv run research-radar provider probe \
  --config config.yaml \
  --provider kimi \
  --model <provider-model-id> \
  --probe json
```

For a local OpenAI-compatible server:

```yaml
model_providers:
  local-llama:
    kind: openai_compatible
    base_url: http://127.0.0.1:8000/v1/chat/completions
    api_key_secret: local_llm.api_key
```

If the local server ignores auth, store a dummy local secret:

```bash
uv run research-radar secrets set-named local_llm.api_key
```

## Anthropic Messages API

Use `anthropic_messages` only for Anthropic's native Messages API wire format:

```yaml
model_providers:
  anthropic:
    kind: anthropic_messages
    base_url: https://api.anthropic.com/v1/messages
    api_key_secret: anthropic.api_key

models:
  task_routes:
    verifier:
      provider: anthropic
      model: <anthropic-model-id>
```

## CLI Agent Providers

Use command-backed providers when the model is reached through an agent runtime rather than a direct
HTTP API.

Codex CLI verifier:

```yaml
model_providers:
  codex:
    kind: codex_cli
    command: /Applications/ChatGPT.app/Contents/Resources/codex
    timeout_seconds: 1800
    reasoning_effort: xhigh

models:
  task_routes:
    verifier:
      provider: codex
      model: gpt-6-luna
```

The Codex timeout is per invocation. New App configurations and YAML providers without
an explicit timeout default to 30 minutes. Saved values still take precedence.
Use a CLI that supports `exec --json`, `-C`, `--no-subagents`, `--no-read-memories`
and `--web-search disabled`. ResearchRadar runs in a temporary directory and reads the
final answer from the last-message file. Timeout diagnostics count known events without
recording their payloads. A silent interval alone does not end the call.

**Unreleased:** A structured Codex CLI `input_too_large` rejection with valid
`actual_chars` and `max_chars` counts maps to `cli_input_limit`. The diagnostic
reports the counts, not the prompt or raw command output. The limit comes from
the CLI, not a hard-coded threshold or a token estimate. A provider rejection
for exceeding the model's context window remains `context_limit`. Neither is
automatically retried.

`reasoning_effort` accepts `medium`, `high`, or `xhigh`. To use a different effort for a
specific route, define another named `codex_cli` provider instance and route that task to it.

When Codex is used for paper reading, the shared Reader sends the canonical single-paper
JSON Schema using `codex exec --output-schema <file>`. This is a per-request constraint:
connection checks, writing and topic knowledge organization do not inherit the Reader schema.
Structured verification uses its own dynamic target-bound schema, even when these tasks share
the same provider instance. The factual-only Reader
schema requires an empty explanation object; the full variant defines paragraph objects.
Both specify experimental observations as `{subject, value}` objects, not strings.

The inspected `0.166.0-alpha.5.1` CLI help documents this option. Later isolated live runs used
the shared schema channel; they do not prove arbitrary-model enforcement or normal CLI/App
end-to-end quality. See [current acceptance](chinese-publication.md). A CLI/backend rejecting
the option or schema fails normally,
without dropping the constraint or automatically updating the executable. Complete JSON
and existing evidence/support checks still run. A malformed constrained answer stops without
a JSON-repair request; schemas constrain structure, not scientific correctness. Schema bytes
are included in input planning and their digest separates cached calls from plain requests
and from other schema variants. Existing cache files are neither cleared nor rewritten.
No additional Python dependency, model default or configuration field is introduced.

CLI `command` accepts an executable followed by arguments. Quote paths and arguments containing
spaces inside the YAML string, for example:

```yaml
command: '"/Applications/Research Tools/codex" --profile "research work"'
```

ResearchRadar splits this string into an argument array; it does not run it through a shell.
The macOS App instead stores one literal executable path selected in the file picker. Spaces and
Chinese characters are supported without manually adding quotes or arguments.

Nonzero CLI exits produce a redacted diagnostic of at most 500 characters, including the exit
code and bounded head/tail excerpts from nonempty stderr and stdout. For Codex, known input
echoes are omitted and JSON events on either stream are reduced to counts before
redaction and truncation. This keeps trailing failure details from being displaced
by startup chatter when progress and App messages apply their existing limits; it is not a full
command transcript. Already-truncated historical artifacts cannot recover their missing output,
and a visible startup warning alone does not establish the final cause of a failed command.
Raw subprocess exceptions are not chained into error tracebacks, avoiding a second copy of the
command and input that would bypass message redaction.
Connection-check excerpts retain both ends after newline escaping, with the truncation marker
included in the same 500-character budget. Local paths may contain spaces, so redaction omits
the rest of an affected line rather than risk exposing a private path suffix; a reason on that
same line may also be omitted. A server response requiring a newer Codex version means the selected
executable needs updating; finding its path alone does not establish model compatibility.

Claude Code compatible CLI:

```yaml
model_providers:
  claude-code:
    kind: claude_code_cli
    command: claude
    timeout_seconds: 900

models:
  task_routes:
    verifier:
      provider: claude-code
      model: sonnet
```

## Switching Models

Probe a provider before routing real research work to it:

```bash
uv run research-radar provider probe \
  --provider kimi \
  --model <provider-model-id> \
  --probe json
```

Common switches:

```bash
# Only switch the paper reader.
uv run research-radar run paper ... --reader-provider kimi --reader-model <model>

# Current source: switch only the Chinese Writer. The older --localization-* names still work.
uv run research-radar run paper ... --language zh --writer-provider codex --writer-model gpt-6.2-sol

# Let Xiaomi handle tasks that are configured for DeepSeek.
uv run research-radar run daily ... --deepseek-provider xiaomi

# Global experiment: route every model task through one provider/model.
uv run research-radar run daily ... --provider qwen --model <model>
```

Choose a provider per task first, then the global `--provider`, then the configured provider
(with `--deepseek-provider` replacing DeepSeek). A task-specific model overrides the model,
not the provider. Use both role flags when switching to a different provider/model pair.

Preview the effect before running:

```bash
uv run research-radar provider routes \
  --config config.yaml \
  --mode daily \
  --deepseek-provider xiaomi
```
