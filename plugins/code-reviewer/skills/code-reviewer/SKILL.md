---
name: code-reviewer
description: >
  Show the Code Reviewer plugin help and route users to its available
  commands. Use when the user asks what the plugin can do, asks for help, or
  invokes /code-reviewer. Do not run reviews, MCP tools, git commands, or
  mutate settings/rules from this skill.
license: MIT
metadata:
  version: 1.0.0
  author: Bryann Torres
  category: code-quality
  tags: [code-review, help, fury]
  command: /code-reviewer
---

# Fury Code Reviewer Help

Always show the following help and stop. Do not call tools or infer an action.

```text
Code Reviewer

Available commands:
  Review current changes:   /code-review
  Review a PR by number:    /code-review <PR_NUMBER>
  Review a PR by URL:       /code-review <PR_URL>
  List or view rules:       /code-reviewer-rules list
  Create, edit, associate,
  move, or delete a rule:   /code-reviewer-rules help
  Preview or test rules:    /code-reviewer-rules help
  Migrate custom rules to
  AGENTS.md / REVIEW.md:    /code-reviewer-agents-md-migration
  View review history:      /code-reviewer-history
  View or change settings:  /code-reviewer-settings help

Rules and settings changes require an explicit confirmation before execution.
```
