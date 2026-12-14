# [PRODUCT NAME]

A driver-first transportation planning and intelligence platform for construction-material hauling.

## What it does

[PRODUCT NAME] helps drivers evaluate work they have already been offered, plan the job, navigate with vehicle-aware guidance as routing capabilities mature, and contribute to shared transportation intelligence.

The initial workflow is to enter an origin and destination, enter the compensation offered by a broker or customer, compare the offer with estimated time and operating costs, and decide whether to accept, negotiate, or decline. The driver makes the decision; the product does not accept work or contact customers on the driver's behalf.

## What it is not

**This is not a job marketplace.** It does not publish job listings, distribute work, run bids, or connect drivers to an employer's dispatch marketplace. Drivers bring their own jobs and offers.

## Initial service area

Chicagoland, northern Illinois, northwest Indiana, and southern Wisconsin counties bordering Illinois.

## Product principles

- Driver-first, with clear control over personal data.
- FOSS and local-first wherever practical.
- Zero-cost infrastructure and data sources by default; paid services require explicit approval.
- Offline-aware design, with sync status and data freshness made visible.
- Verified facts kept distinct from driver reports, estimates, and unverified information.
- No hidden location tracking or public live-truck map.
- No employer access to a driver's private offers, decisions, trips, location history, or finances by default.
- No mileage-based compensation. Route distance may support navigation and fuel estimates, not job pricing.

## Initial product areas

- **Plan:** enter and organize a job.
- **Rates:** evaluate hourly, per-load, per-ton, and negotiated fixed-price offers.
- **Map:** discover facilities and, as validated capabilities become available, plan truck-suitable routes.
- **Yard:** manage vehicle and equipment information.

The first implementation milestone is a tested job-evaluation workflow. Live truck navigation, real-time traffic, community queue intelligence, OCR, broker settlements, and advanced equipment management are later capabilities.

## Technical direction

The current candidate architecture is a Flutter mobile application, a Django and Django REST Framework backend, PostgreSQL with PostGIS, and open-source mapping and routing components. These choices remain subject to compatibility, licensing, and regional validation. This repository does not claim that a production stack has been deployed.

## Repository status

This repository is being initialized. Product requirements and technical specifications are in the planning stage. No production application is represented as complete.

The working product name remains **[PRODUCT NAME]** until a final name is approved.

See [docs/README.md](docs/README.md) for documentation structure and change rules.
