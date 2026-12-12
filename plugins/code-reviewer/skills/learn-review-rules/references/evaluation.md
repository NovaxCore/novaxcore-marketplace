# Temporal evaluation

## Distinguish retrieval from reviewer evaluation

Validating the extractor demonstrates API coverage. Validating frontmatter demonstrates skill structure. Neither demonstrates good rules or improved precision. First audit a real sample with verifiable outcomes and record classification errors; then measure the catalog's effect.

## Backtest without temporal leakage

1. Split by decision time and change families, rather than merge date alone. For example, learn from decisions available up to T and evaluate after T. Releases, cherry-picks, and stacked PRs for the same change cannot appear on both sides as independent cases.
2. Freeze rules, policies effective at T, training evidence, and parameters. Do not use future AGENTS versions, replies, exceptions, or metrics to construct rules evaluated in the past.
3. Reconstruct the snapshot visible to the reviewer before the first relevant evaluation comment. A PR's first commit may be incomplete or differ from its first review; document base/head SHAs and availability evidence. If reconstruction is impossible, exclude the case or label the evaluation approximate.
4. Run the same reviewer with and without the catalog on identical code, context, and budget. Use isolated stores for the baseline and variant so ambient approved updates cannot leak into either arm; provide the frozen catalog explicitly or through a controlled store. Freeze the reviewer version as well as the catalog. Do not review the already-corrected final head.
5. Evaluate findings using technical evidence and human adjudication when needed. Absence of a matching human comment does not prove a false positive. A human comment may also be wrong.

For open PRs, future outcomes are unknown/censored. Do not impute them as rejected or unapplied. Reading edited comments today may introduce future text: disclose possible leakage without historical versions. Do not assign exact dates to events the API does not preserve.

## Useful metrics

- **Adjudicated precision:** valid findings / evaluated findings, with n, criteria, and pending cases reported separately.
- **Coverage of eligible human concerns:** valid concerns anticipated / evaluable valid concerns in the human set. This is a coverage proxy, not recall of every possible defect.
- **Verified adoption per rule:** corresponding verified changes / presented findings with sufficient follow-up. Exclude pending cases and show denominators and observation window.
- **False positives and cost:** noisy rules, findings per PR, duplicates, and review time. Do not downgrade rules solely for infrequent activation or rare risks.
- **Review cycle:** rounds and duration, controlling for PR size/type, authors, bots, and seasonality. Threads per PR measure density, not review rounds or causes of delay.

Outdated Rate may be reported as a separate proxy; never rename it acceptance. Before/after improvement does not establish causality without a comparable design. Do not promise percentage reductions or adopt universal thresholds before calibration.

## Skill acceptance cases

Test at least the cases affecting catalog inferences: User account publishing AI; dismissed resolved thread; thread outdated due to unrelated refactoring; “fixed” without a corresponding patch; applied change with an open thread; explicit exception versus false premise; repeated bot output and duplicate backport; conflicts across architectural layers; open PR without an outcome; policy edited after the temporal cutoff; nested pagination; partial errors or drifting snapshots.

For each case, require an appropriate decision and evidence or explicit abstention. Do not write tests that merely compare SKILL.md wording.