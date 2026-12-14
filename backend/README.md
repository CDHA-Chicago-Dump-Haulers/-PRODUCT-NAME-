# Backend

This directory contains the Django backend for [PRODUCT NAME].

## Current foundation

- Django 5.2 LTS, pinned to the selected patch release.
- Django REST Framework is installed and configured with authenticated-by-default API permissions.
- The custom `accounts.User` model uses a UUID primary key and case-insensitive email identity. A dedicated authentication backend supports that identity; Django emits its informational `auth.W004` warning because uniqueness is enforced by a case-folded database constraint rather than the field's ordinary unique flag.
- SQLite is the zero-configuration development and test database.
- The user model is defined before any other domain models so it can be used from the first database migration.
- Driver profiles separate login identity from operating role and preferences.
- Supported onboarding roles are independent owner-operator and company-employed driver.
- A minimal company identity is recorded for company-employed drivers; it grants no employer access to private driver data.
- Role changes are recorded in append-only application history with sequential events.
- Preferred language choices are English, Spanish, and Polish.

## Local development

Use Python 3.14 and create an isolated virtual environment outside any production or personal software environment. Then install:

```bash
python -m pip install -r requirements.txt
python manage.py check
python manage.py migrate
python manage.py test
```

Set `DJANGO_SECRET_KEY` and `DJANGO_ENV=production` before any production deployment. The development fallback secret is intentionally rejected in production mode.

## Driver role and privacy boundary

Use `accounts.services.set_operating_role()` to create or change a driver's operating role. It validates the company relationship and records a role-history event in the same transaction. Repeating the current role/company is an idempotent no-op.

The employer relationship is descriptive only at this stage. It does not create an employer login, fleet administrator, reporting permission, or access to private jobs, offers, decisions, trips, GPS, finances, tickets, documents, or community contributions. Authorization must be implemented explicitly by each future domain service; a company foreign key is never an access grant.

## Database boundary

SQLite is only the initial development/test default. PostgreSQL and PostGIS are a later, separately validated infrastructure milestone. PostGIS must be provisioned by a database administrator; it is not enabled through an application migration. No production deployment or database installation is part of this foundation.

## Scope

This backend is not a job marketplace. It supports driver-entered job evaluation, truck-aware navigation, and transportation intelligence. No job listings, bidding, dispatch marketplace, or work distribution are implemented here.

## Fleet and vehicle configuration foundation

The `fleet` domain separates equipment identity, legal ownership, operating authorization, physical axle structure, combinations, and immutable configuration snapshots.

- Vehicles and trailers have exactly one recorded legal owner: an individual account or a company.
- Company ownership and an employer relationship do not grant a driver access. Vehicle and trailer operating grants are explicit, time-bounded records.
- Axle assemblies represent physical axle groups; each physical axle has its own ordered record. Tandem and tridem groups therefore retain their actual two or three axles.
- A straight truck configuration requires at least two physical axles.
- Dimensions are millimetres, masses are kilograms, fuel capacity is litres, and fuel economy is US miles per US gallon.
- Manufacturer GVWR, registered gross weight, operational gross limit, empty weight, and payload capacity are separate fields; none is silently substituted for another.
- A vehicle combination links one powered vehicle to zero or more ordered trailers.
- `fleet.services.create_configuration_snapshot()` checks current operating access and captures the powered vehicle, axle groups, physical axles, trailers, dimensions, weights, and fuel assumptions into a SHA-256 identified immutable revision.
- Driver vehicle selection is a separate time-bounded assignment record. Switching configurations closes the previous assignment; repeating the current selection is idempotent. Jobs and trips should reference the snapshot, not mutable equipment records. Equipment is retired by status rather than deleted.

The first fleet increment establishes domain records and snapshot creation. Public API endpoints, mobile editing workflows, driver selection history, and jurisdiction-specific legal-weight calculations remain later work.


## Facilities domain foundation

The `facilities` app owns facility identity and the physical operating hierarchy:

`FacilityOperator → Facility → FacilitySite → FacilityAccessPoint`.

- A facility is not a site, and a site is not a truck entrance. Truck entrance, exit, scale, loading, unloading, check-in and office access points are distinct records with their own coordinates, direction and instructions.
- Sites carry an IANA time zone and their own address/coordinates. The site location is never silently substituted for a truck access point.
- Services and materials are separate site-specific records. Unknown, reported, confirmed, temporarily unavailable, historical and not-offered material states remain distinct.
- Vehicle eligibility limits are explicit. A missing maximum dimension, weight or axle count means unknown, not unlimited.
- Source records preserve retrieval time, original payload, content hash, licensing/terms and explicit use approval. Records default to unverified; ingestion never silently publishes a verified fact.
- Verification events and correction submissions are append-only. A driver correction proposes changes; it does not overwrite canonical facility facts.
- Facility and site records use effective dates and status rather than destructive deletion.

Facility schedules are activity-specific and versioned by site, with local IANA time zone, recurring and seasonal windows, overnight operation, last-admission and service-start cutoffs, plus date-specific holiday and temporary exceptions. A new revision closes the previous revision at its effective start date (exclusive end boundary); schedule windows and exceptions are immutable after creation. Evaluation precedence is temporary exception → holiday exception → seasonal window → recurring window. Conflicts and unverified facts never become an optimistic “open” result. The schedule evaluator returns a versioned result with its window, exception and source-record manifest. Source ingestion is staged separately from published facility facts. Source approval is explicit and audited; ingestion runs preserve candidate payloads, hashes and human review decisions, and candidates are not automatically published. Candidate approval is not the same as publication. No external source connector, regional data load, or field verification has been started.
