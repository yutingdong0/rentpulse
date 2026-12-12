# Maintainer agreement

- Explain the goal, trade-offs and smallest useful task before implementation.
  Get maintainer approval before advancing phases, creating a public repository,
  pushing, merging a PR or publishing a release.
- Work independently from official sources. Do not copy or build on FlatRadar.
  Respect access rules and rate limits. In the local browser beta, pause
  the affected tab for at least 15 minutes on an access challenge or rate
  limit, then retry with a normal page reload. A repeated challenge starts
  another cooldown. Never solve or bypass a challenge, apply for a home,
  or reserve one.
- Keep acquisition, parsing, storage, event detection, filtering and delivery
  separable. Prefer simple Python and HTTP. Document evidence for added complexity.
  Never infer bedrooms from area or treat failed observations as empty inventory.
- Use focused branches and atomic Conventional Commits. Review the staged diff,
  exclude unrelated changes and secrets, run relevant tests and lint, and report
  actual results. Never commit credentials, cookies, personal data or raw captures.
- Once hosted, track acceptance criteria in GitHub Issues grouped by milestone.
  Link PRs to issues and update their status and project docs as work progresses.
  Add GitHub Actions for tests and lint with the first Python code.
- Before release, verify milestone behavior, rerun checks, update documentation
  and CHANGELOG.md, and prepare release notes. Use SemVer tags and GitHub Releases.
  Never backdate work or invent results.
