# Documentation

This directory contains the product and engineering specifications for [PRODUCT NAME].

## Documentation areas

- **Product:** vision, product requirements, user workflows, MVP scope, and acceptance criteria.
- **Architecture:** system boundaries, application structure, service responsibilities, and integration decisions.
- **Backend:** Django apps, data models, API contracts, migrations, and domain services.
- **Mobile:** Flutter structure, navigation, offline behavior, accessibility, and localization.
- **Data and intelligence:** facility records, source provenance, verification, restrictions, community observations, and analytics.
- **Security and privacy:** identity, permissions, data lifecycle, retention, and threat controls.
- **Operations:** development, testing, deployment, backups, monitoring, and recovery.

## GitHub repository setup

See [GitHub setup](GITHUB_SETUP.md) for the recommended `main` branch protection rules and verification steps.

## Status and authority

Documents must identify whether content is proposed, approved, implemented, or retired. A specification is not evidence that a feature has been implemented or tested.

When documents conflict, the latest explicitly approved product-scope decision takes precedence. Record material decisions and update affected specifications rather than silently changing requirements.

## Data handling

Do not commit passwords, API keys, access tokens, private driver records, precise personal location histories, customer-confidential documents, or production database exports. Use synthetic data in examples and tests.

## Scope guardrails

The product is a driver-first job-evaluation, navigation, and transportation-intelligence platform. It is not a job marketplace. Drivers bring their own work offers. Mileage is not a compensation method or job-pricing input.
