# GitHub Repository Setup

This guide records the recommended GitHub settings for the repository. These settings are configured in GitHub's web interface; the repository automation integration used for file changes does not currently expose ruleset write operations.

## Protect the `main` branch

Open:

https://github.com/CDHA-Chicago-Dump-Haulers/Product-Name/settings/rules

Create a new branch ruleset with:

- **Name:** Protect main
- **Enforcement status:** Active
- **Target branches:** Include the default branch or target the branch pattern `main`

Enable these rules:

1. **Require a pull request before merging.**
   - Required approvals: **0**. This is a single-maintainer project; requiring another person's approval would block normal work.
   - Do not require code-owner review.
2. **Require status checks to pass.**
   - Select the check named **Validate repository foundation**.
   - Do not require branches to be up to date initially.
3. **Require conversation resolution before merging.**
4. **Restrict deletions.**
5. **Block force pushes.**

Do not add a bypass actor for routine work. Do not enable rules that require a second reviewer, signed commits, or an external deployment environment at this stage.

Save the ruleset.

## Verify the settings

After saving, return to the rulesets page and confirm that **Protect main** is Active and targets `main`.

The required status check is produced by:

`.github/workflows/repository-checks.yml`

The workflow currently validates the repository foundation files and checks that the README retains two important product boundaries: this is not a job marketplace, and mileage is not a compensation method.

## Current verified state

- The repository validation workflow is enabled.
- The workflow has completed successfully on pushes to `main`.
- The successful job/check name is **Validate repository foundation**.
- The pull-request template is present.
- No repository rulesets were present at the time this guide was prepared.
- The connected integration could not read classic branch-protection settings and does not provide a ruleset creation/update action. Therefore, branch protection must be saved through GitHub's web interface and then verified there.

## Later improvements

When application code exists, expand CI to run backend formatting, static checks, Django tests, migration checks, and mobile analysis/tests. Do not make checks required until they exist and are reliably passing.
