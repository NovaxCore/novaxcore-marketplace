# Security Review: icm-architect Python Scripts

## Scope

Reviewed the Python scripts used by the `icm-architect` plugin:

- `plugins/icm-architect/skills/icm-architect/scripts/index.py`
- `plugins/icm-architect/skills/icm-architect/scripts/links.py`
- `plugins/icm-architect/skills/icm-architect/scripts/quotes.py`
- `plugins/icm-architect/skills/icm-architect/scripts/viz.py`

The review considered the plugin context: scripts process repository and knowledge-base Markdown, including frontmatter and source-derived content, then generate local HTML or plain-text artifacts.

## Findings

| # | Severity | File | Lines | Vulnerability | Confidence |
|---|----------|------|-------|---------------|------------|
| 1 | 🟠 HIGH | plugins/icm-architect/skills/icm-architect/scripts/viz.py | 132-133, 335-336, 522-525 | Stored cross-site scripting through unsanitized graph names, JSON script values, and Markdown rendered into `innerHTML` | 9/10 |

## Finding 1: Stored cross-site scripting in generated visualization

`viz.py` reads repository-controlled names and Markdown bodies and inserts them into a generated local HTML page.

At `viz.py:132-133`, the bundle JSON is assigned to JavaScript and embedded in `SHELL`. At `viz.py:335-336`, `__NAME__` and `__DATA__` placeholders are replaced with values that are not guaranteed to be safe in a script context. Although `</` is escaped in bundle JSON, other script-breaking sequences and HTML/JavaScript context issues can remain.

At `viz.py:522-525`, Markdown is parsed with `marked.parse()` and assigned directly to `bodyEl.innerHTML`. Markdown HTML, event-handler attributes, and unsafe link schemes can execute or trigger unwanted behavior when the visualization is opened.

### Exploit scenario

An attacker provides a malicious repository or source bundle containing injected Markdown, frontmatter, or graph names. A user runs `viz.py` and opens `viz.html`. The payload can execute in the local HTML page, access `window.BUNDLE`, exfiltrate repository-derived data, or manipulate the viewer.

### Remediation

- Escape all values embedded into inline JavaScript, including HTML-sensitive characters and JavaScript line separators, or serialize graph data into an external JSON resource.
- Escape or strip raw HTML before Markdown rendering.
- Use an allowlist-based HTML sanitizer and reject unsafe URL schemes such as `javascript:` and `data:` where inappropriate.
- Apply a restrictive Content-Security-Policy to the generated HTML.
- Add rendering tests with malicious names, frontmatter, Markdown HTML, event handlers, and unsafe URLs.

## Additional assessment

No additional high-confidence security findings were identified in the reviewed Python scripts. In particular, no confirmed command execution, network access, secret handling, or direct prompt-injection execution issue was found in the plugin scripts. Markdown content is data processed for generated artifacts, but the `marked.parse(...); innerHTML` path may turn that data into executable browser code.

