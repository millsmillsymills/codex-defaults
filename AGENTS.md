# Repository guidance

## Code review

- In manual pull request reviews, use the `contrarian:contrarian` skill in Codex or
  `/contrarian:contrarian` in Claude Code. Prioritize public pull requests. Within
  authorized, benign review scope, try to disprove material claims about correctness,
  integration, or safety.
- Check the exact reviewed revision. Record its SHA, the claims tested, how to reproduce each
  countercheck, its result, and any gaps in coverage. Follow the repository's evidence,
  signing, approval, and hold requirements.
- If the skill is unavailable, report that limitation and run an independent, bounded check
  against the same claim at the same revision.
