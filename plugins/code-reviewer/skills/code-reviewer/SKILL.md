---
name: code-reviewer
description: >
  Show the Code Reviewer plugin help and route users to its available
  skills. Use when the user asks what the plugin can do, asks for help, or
  invokes /code-reviewer. Do not run reviews, MCP tools, git commands, or
  mutate settings/rules from this skill.
license: MIT
metadata:
  version: 1.0.0
  author: Bryann Torres
  category: code-quality
  tags: [code-review, help]
  command: /code-reviewer
---

# Code Reviewer Help

Always show the following help and stop. Do not call tools or infer an action.

```text
Code Reviewer

Available skills:
  Review current changes:       code-reviewer:adversarial-review
  Explore code in depth:        code-reviewer:deep-exploration
  Read shared review rules:     code-reviewer:review-rules
  Learn from review history:    code-reviewer:learn-review-rules
  Retrospective for one PR:     code-reviewer:learn-from-pr
  Apply approved rule changes:  code-reviewer:update-review-rules
  Publish approved rules:       code-reviewer:sync-review-rules

PR-learning skills require an explicitly selected repository and PR scope.
Rule activation requires explicit approval; publication requires authorization.
```
