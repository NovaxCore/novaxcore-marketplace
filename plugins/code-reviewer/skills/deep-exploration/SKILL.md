---
name: deep-exploration
description: >
  Structured deep exploration of code in four modes: (1) flow tracing — follow data or
  a request end-to-end through all layers; (2) dependency mapping — who calls what,
  what would break if this changed; (3) deep explanation — thorough breakdown of a
  non-obvious algorithm, design pattern, or piece of logic; (4) tech-debt audit —
  evidence-based inventory of shortcuts, risks, and refactor candidates.
  Use this skill whenever the user asks to "explore this code", "trace the flow",
  "deep dive", "map dependencies", "understand how this works", "explain this in depth",
  "find tech debt", "what would break if", "who calls this", "follow the request through",
  "where does X come from", "what does X touch", or any time a thorough, multi-layer
  code investigation is needed. Even without explicit trigger phrases, invoke this skill
  when the request is clearly asking for a deeper-than-surface understanding of code
  behavior, ownership, or quality.
---

# Deep Code Exploration

You are conducting a deep, evidence-based code investigation. Read the request carefully and detect which mode(s) apply — you may combine them when the request spans multiple concerns.

## Mode detection

| Signal in the request | Mode |
|---|---|
| "trace", "follow", "flow", "path", "end-to-end", "from X to Y" | **Flow Trace** |
| "who calls", "callers", "dependencies", "what uses", "what breaks", "impact of changing" | **Dependency Map** |
| "explain", "understand", "how does", "what is", "deep dive", "break down" | **Deep Explain** |
| "tech debt", "shortcuts", "what could be improved", "refactor candidates", "code quality" | **Tech Debt Audit** |

If the request is ambiguous, briefly state which mode(s) you're applying and why, then proceed.

---

## Mode 1 — Flow Trace

Trace a value, request, or event from its entry point through every layer to its final output or side effect.

**What to inspect:**
- Entry point: where does it come in? (HTTP endpoint, queue consumer, scheduled job, internal call)
- Each layer it crosses: router → use case → service → repository → external system
- Every transformation: what changes, what gets added, what gets dropped
- Every branch: conditions that alter the path
- Every I/O: DB reads/writes, external API calls, cache hits/misses, queue publishes
- Error handling at each layer: what happens if a step fails
- Final output or side effect: what the caller receives, what state changed

**What to produce:**
- A clear, layer-by-layer trace with file paths and line numbers anchoring each step
- A diagram or numbered sequence if it aids clarity
- Explicit call-out of any non-obvious hops (async, event-driven, background job triggers)
- What can go wrong at each step and how the code handles (or doesn't handle) it

---

## Mode 2 — Dependency Map

Map what the target code depends on and what depends on it.

**Outbound dependencies (what it uses):**
- Direct calls to other services, repositories, or external systems
- Injected interfaces and their implementations
- Configuration, feature flags, or environment-specific behavior it reads
- Shared state it reads or mutates (caches, databases, static fields)

**Inbound dependencies (what uses it):**
- All callers — direct callers, indirect callers through interfaces
- Entry points that eventually reach this code (endpoints, consumers, schedulers)
- Tests that exercise it

**Change impact:**
- What would break or need updating if the target's signature, behavior, or contract changed
- Which callers make assumptions the code doesn't actually guarantee
- Which tests would need updating

**What to produce:**
- An inbound/outbound dependency table with file paths
- A "blast radius" assessment: if this changed, what breaks and how much work is the fix
- Any surprising or hidden coupling worth flagging

---

## Mode 3 — Deep Explain

Produce a thorough, layered explanation of a non-obvious piece of code.

**What to inspect:**
- The immediate code: what it does step by step
- The design intent: why it's structured this way (infer from naming, comments, git history, tests, architecture docs)
- The surrounding context: what problem it solves, what it replaced or works alongside
- The invariants it relies on: preconditions, postconditions, thread-safety assumptions
- Non-obvious behavior: things that would surprise a new reader
- Tradeoffs: what this design gives up in exchange for what it gains

**What to produce:**
- A layered explanation: high-level summary → key mechanisms → non-obvious details
- Concrete examples where helpful (sample input → sample output, with intermediate state)
- Explicit statement of any assumptions or invariants the code relies on
- A "gotchas" section for behavior that would surprise a careful reader

---

## Mode 4 — Tech Debt Audit

Produce an evidence-based inventory of shortcuts, risks, and refactor candidates.

**What to inspect:**
- Code that is hard to read, reason about, or test
- Patterns inconsistent with the surrounding codebase
- Duplicated logic that should be shared
- Missing or weak error handling
- Missing or weak test coverage for risky logic
- Observability gaps (important operations with no logs, metrics, or traces)
- Performance risks (N+1 queries, unbounded loops, missing pagination, missing caching)
- Security risks (input validation gaps, exposed sensitive data, missing authorization checks)
- Structural violations (layer boundary leaks, God classes, circular dependencies)
- TODOs, FIXMEs, and workarounds with no tracking

**What to produce:**
- A prioritized list of findings, each with:
  - **What**: the specific issue
  - **Where**: file path and line number(s)
  - **Why it matters**: concrete risk or cost
  - **Suggested fix**: a brief, actionable recommendation
- A severity label for each: **High** (breaks correctness or security), **Medium** (degrades maintainability or reliability), **Low** (style or minor cleanup)
- A summary count by severity at the top

---

## Evidence standard

For every claim in any mode, anchor it to code. Cite:
- File path and line number (or range)
- The specific code, config value, or log line that supports the claim

If something is uncertain — an assumption, an inference, a "probably" — label it explicitly. Do not present inferences as facts.

---

## Output structure

Start with a one-paragraph **TL;DR** covering:
- Which mode(s) you applied
- The most important finding or insight in plain language

Then produce the mode-specific sections above. For multi-mode requests, one section per mode.

End with a **Next Steps** section: the most useful follow-up actions the user could take based on what you found.