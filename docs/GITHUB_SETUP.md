# GitHub Repository Setup

This guide records the recommended GitHub settings for the canonical repository:
https://github.com/CDHA-Chicago-Dump-Haulers/-PRODUCT-NAME-

## Protect the `main` branch

Open:
https://github.com/CDHA-Chicago-Dump-Haulers/-PRODUCT-NAME-/settings/rules

Create a branch ruleset with:

- **Name:** Protect main
- **Enforcement status:** Active
- **Target branches:** Include the default branch or target the branch pattern `main`

Enable these rules:

1. **Require a pull request before merging.**
   - Required approvals: **0** for the single-maintainer project.
   - Do not require code-owner review.
2. **Require status checks to pass.**
   - Select the check named **Validate repository foundation** after it has completed successfully on this repository.
   - Do not require branches to be up to date initially.
3. **Require conversation resolution before merging.**
4. **Restrict deletions.**
5. **Block force pushes.**

Do not add a bypass actor for routine work. Do not enable rules that require a second reviewer, signed commits, or an external deployment environment at this stage.

## Verify the settings

After saving, return to the rulesets page and confirm that **Protect main** is Active and targets `main`.

The required status check is produced by:
`.github/workflows/repository-checks.yml`

Do not mark the check as required until it has passed on this repository.

## Later improvements

Expand CI as application code matures to include backend formatting, static checks, Django tests, migration checks, and mobile analysis/tests. Do not make checks required until they exist and are reliably passing.
