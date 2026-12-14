# Contributing

Thank you for helping improve [PRODUCT NAME]. Changes should be small, reviewable, tested, and consistent with the approved product requirements.

## Before changing code

1. Identify the relevant requirement or documented issue.
2. Check the owning domain and existing architecture decisions.
3. Avoid introducing new dependencies, paid services, or external data obligations without explicit approval.
4. Keep unrelated changes out of the same pull request.

## Change workflow

- Use a focused branch for each change.
- Open a pull request against `main`.
- Explain the user-visible behavior and affected domains.
- Include tests and documentation updates where appropriate.
- Do not merge a change that has failing required checks or unresolved high-impact review findings.

## Product boundaries

- This is not a job marketplace; do not add job publishing, bidding, or work distribution.
- Drivers enter their own offers and make their own accept, negotiate, or decline decisions.
- Supported compensation modes are hourly, per-load, per-ton, and negotiated fixed-price.
- Do not add mileage-based compensation or use mileage as a job-pricing input.
- Preserve the distinction between verified facts, driver reports, estimates, stale data, and unknown information.
- Do not introduce hidden tracking or employer access to private driver information.

## Data and migrations

- Preserve canonical ownership of domain data.
- Treat migrations as production data changes: review dependencies, constraints, reversibility, and upgrade behavior.
- Do not use fake migrations or bypass database safeguards to make a migration pass.
- Preserve immutable history for offers, estimates, decisions, and financial corrections.
- Use explicit units and decimal-safe money calculations.

## Security and privacy

- Never commit secrets, credentials, private keys, personal driver data, precise location histories, or customer-confidential records.
- Enforce authorization on the server, not only in the client.
- Use synthetic data in tests and examples.
- Document data collection, retention, and deletion implications for changes that handle personal information.

## Testing

Run the relevant automated tests and checks for every change. Add regression coverage for bug fixes and boundary cases for calculations, permissions, sync, and data integrity.

Do not describe a change as tested unless the tests were actually run and their results are known.
