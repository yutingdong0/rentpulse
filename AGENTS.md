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
- Before each commit, check the effective author with `git var GIT_AUTHOR_IDENT`.
  For commits authored by the maintainer, use
  `80045002+yutingdong0@users.noreply.github.com` as the repository-local
  `user.email`. Correct any conflicting author override before committing,
  and preserve the original authorship of contributions by other people.
- Once hosted, track acceptance criteria in GitHub Issues grouped by milestone.
  Link PRs to issues and update their status and project docs as work progresses.
  Add GitHub Actions for tests and lint with the first Python code.
- Before release, verify milestone behavior, rerun checks, update documentation
  and CHANGELOG.md, and prepare release notes. Use SemVer tags and GitHub Releases.
  Never backdate work or invent results.

## GitHub repository

- The project is hosted at [yutingdong0/rentpulse](https://github.com/yutingdong0/rentpulse),
  also linked at the top of README.md. The original development
  checkout had no configured Git remote when verified on 2026-12-17. Check
  the current checkout before relying on its remote configuration.
- Before reporting whether work is on GitHub, check the working tree, local
  commits, and `git remote -v`. If no remote is configured, use the repository
  URL from README.md for a read-only query such as `git ls-remote --heads <url>`.
  Compare commit IDs or verify ancestry when establishing whether a local
  commit is on the target branch. A missing remote or matching branch name
  alone cannot establish whether a commit is on GitHub. If verification is
  blocked, report what was verified and what is unknown.

## Keep these instructions current

- After each project change, review AGENTS.md before handing off. Update it
  in the same change if the repository location, checkout setup, approved
  phase, maintainer agreement, or standing development workflow has changed.
  Verify changed facts and keep the README consistent when both files cover
  the same information. Routine changes need no AGENTS.md edit when its
  guidance still applies. Query live branch and push status when needed.
