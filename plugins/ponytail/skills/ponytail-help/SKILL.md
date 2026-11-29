---
name: ponytail-help
description: >
  Quick-reference card for all Ponytail modes, skills, and commands. One-shot
  display, not a persistent mode. Use when the user says "/ponytail-help",
  "ponytail help", "what ponytail commands", or "how do I use ponytail".
---

# Ponytail Help

Display this reference card when invoked. It is one-shot: do not change mode,
write flag files, or persist state.

## Levels

| Level | Trigger | What changes |
|---|---|---|
| **Lite** | `ponytail lite` | Build what was requested; name the lazier alternative in one line. |
| **Full** | `ponytail` | Enforce the ladder: YAGNI → stdlib → native → one line → minimum. Default. |
| **Ultra** | `ponytail ultra` | Prefer deletion before addition; challenge requirements before building. |
| **Off** | `ponytail off`, `stop ponytail`, or `normal mode` | Deactivate Ponytail; resume with `ponytail`. |

Where the host supplies a persistence hook, the level remains until changed or
the session ends. This instruction-only plugin has no hook yet, so explicit
levels apply to the current request in hosts without one.

## Skills

| Skill | Trigger | What it does |
|---|---|---|
| **ponytail** | `ponytail` | Lazy mode itself: the simplest solution that works. |
| **ponytail-review** | `ponytail-review` | Over-engineering review, e.g. `L42: yagni: factory, one product. Inline.` |
| **ponytail-audit** | `ponytail-audit` | Whole-repo over-engineering audit: ranked list of what to delete. |
| **ponytail-debt** | `ponytail-debt` | Harvest `ponytail:` shortcut comments into a tracked ledger. |
| **ponytail-help** | `ponytail-help` | This card. |

In Codex, use the skill picker or the namespaced skill identifiers shown by the
host, such as `$ponytail:ponytail`, `$ponytail:ponytail-review`, and
`$ponytail:ponytail-help`. This local adaptation includes a Claude plugin
descriptor but no dedicated `commands/` adapters; in Claude Code, invoke the
installed skills through the host's available plugin-skill interface.