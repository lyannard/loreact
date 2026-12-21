# AI engine and agent protocol
## Provider selection
Candidate Qwen3-4B-Instruct-2507 via llama.cpp, local development only if hardware adequate. Verify exact model license, quantized artifact source/hash, tokenizer/chat template, context size, tool-call parsing and throughput; do not assume small model works reliably. Use provider interface `complete(messages, tools, schema, budget) -> ModelResponse` returning content/tool calls, provider request ID, token counts, latency, model/version. llama.cpp compatible endpoint and template vary by build; test actual pinned version with native function call and structured JSON. Alternative authorized hosted provider if local deployment too slow; API separate from ChatGPT/Claude coding subscriptions; set spend cap and review age/account terms and data processing. Never send confidential documents without permission. No fine-tuning required. Deterministic fake provider for unit tests only, prohibited in real agent demonstration.
## Logical agents share one model
Interviewer: ask one adaptive question, capture repeatable decision, exceptions, provenance and unknowns. Compiler: propose constrained JSON rule draft; not activate. Executor: interpret high-level job goal, plan bounded tasks, call real tools adaptively; use actual tool results. Verifier: deterministic checks outside LLM; model may propose conflicts but cannot assign verified status. Human reviewer resolves unsupported evidence and approves rules. Payment is deterministic server-only.
## Interview lifecycle
Create session with goal and scope; fetch only permitted expert notes. Each turn persist question and answer with IDs, ask followup on gaps. Model returns strict object (question or ready, facts with supporting message IDs, unresolved gaps). Do not claim capture of tacit knowledge beyond recorded statements. Limit 20 turns and 2000 chars/answer initially, user can save/resume. Expert confirms summary; compile from confirmed messages only, validate DSL, reject unsupported operations, save draft. Model-generated scenarios are suggestions; expert defines expected answers independently. Run regression, review diff/hash and approve. New rules never alter running job versions.
## Job agent loop (pseudocode)
```
ctx = load_immutable_job_context(job_id, tenant, fence)
plan = provider.plan(goal, allowed_tools, bounded_source_metadata)
for candidate in bounded_candidates:
    state = load_checkpoint(candidate)
    while state.steps < 12 and within_time_and_token_budget():
        response = provider.complete(state.messages, scoped_tools)
        call = validate_exact_tool_schema(response.tool_call)
        enforce_context_permissions(call, ctx, candidate)
        result = execute_registered_function(call, ctx)
        persist_redacted_tool_event_and_checkpoint(result, fence)
        if candidate_ready_for_validation(result): break
        if repeated_call_or_blocked(result): mark_review(); break
    independently_validate(candidate, pinned_rule, source_evidence)
freeze_eligible_version_or_wait_for_review()
```
Planner cannot mutate state directly. Real tool events include actual start/end, tool name, result status, latency, correlation, safe summary; never display hidden chain of thought or unredacted results. No fake progress. One or more tool calls per model turn bounded to 12/candidate, max 200 rows, 30s provider timeout, max 2 transient retries with exponential backoff and jitter; cap total job wall time (initial 15 min, tune from benchmark). Batch simple extraction chunks to reduce calls; deterministic checks need no LLM. Provider failures mark job failed/retryable or affected record needs review; no silent fallback to fake. Repeated tool-call signature terminates. A candidate may be verified only after deterministic evidence and rule checks, not model confidence.
## Evidence validation
Each extracted field references document digest and exact page/row/cell/fragment; validate quoted substring against parsed source and normalize via explicit transformations. Computed fields link inputs + formula rule version. Expert-confirmed values link actor and actual evidence or explicitly labeled assertion; policy decides whether assertion sufficient. Missing/contradictory unsupported fields cannot be silently filled. Evidence support is not certification of physical product truth. Keep source raw vs normalized distinct, retain version and checksum. No external network lookup unless future approved tool scope is added.
