# WardLight AI Postpartum Monitoring

## Scope

This module supports simulation-only maternal postpartum
documentation following a completed delivery episode.

It does not provide clinical diagnosis, treatment recommendations,
validated clinical alerts or autonomous medical decisions.

## Implemented functionality

- Delivery review and correction history
- Individual newborn registration and linkage
- Maternal postpartum observation recording
- Delivery-specific historical observation retrieval
- Maternal pulse trend visualization
- East Africa Time recording and display
- Date filtering and pagination
- Responsive desktop and mobile interfaces
- Read-only historical delivery records
- Transactional observation persistence
- Idempotent submission handling

## Supported measurements

| Measurement | Code | Unit |
|---|---|---|
| Maternal pulse | maternal_pulse | /min |
| Vaginal bleeding | vaginal_bleeding | Text |
| Lochia | lochia | Text |
| Uterine tone | uterine_tone | Text |

## Storage architecture

Postpartum observations reuse maternity panels and readings.

The postpartum_links table permanently associates each
observation panel with its original delivery episode.

Composite foreign keys enforce patient and pregnancy ownership.

## Database migrations

- pp228124d801 - Postpartum linkage storage
- pp228124d802 - Relationship and timestamp safeguards
- pp228124d803 - Measurement protection

## Recording safeguards

- Completed simulation delivery required
- Active pregnancy required for new recording
- Maternal observations only
- Explicit timezone-aware observation timestamps
- Observations cannot precede delivery completion
- Future observations rejected
- Measurement catalogue validation
- Duplicate submission protection
- Atomic panel, reading and linkage persistence

## Correction handling

Invalidating a delivery preserves its original completion
timestamp and associated postpartum history.

New recording against an invalidated delivery is rejected.

Historical postpartum observations are not automatically
transferred to a replacement delivery.

## API

POST and GET

    /patients/{patient_id}/pregnancies/{episode_id}/deliveries/{delivery_id}/postpartum/observations

Recording requires an Idempotency-Key UUID header.

History supports pagination and timezone-aware date filtering.

## Verification

The Block 14 verification run reported:

- 1,367 backend unit and regression tests passed
- 117 PostgreSQL behavioral checks passed
- 54 postpartum integration checks passed
- 21 migration revisions verified
- Desktop browser verification at 1280 pixels
- Mobile browser verification at 360 pixels
- No backend errors, failures or skipped tests
- Isolated PostgreSQL migration lifecycle verified
- Concurrent identical and conflicting submissions verified

The PostgreSQL behavioral and integration checks are separate
from standard unittest discovery.

## Deployment status

Database migrations were verified using independent temporary
PostgreSQL clusters.

Repository publication does not automatically apply migrations
to an existing application database.

## Limitations

- Synthetic simulation use only
- New postpartum recording currently requires an active pregnancy
- No validated postpartum clinical scoring
- No autonomous treatment recommendations
- Dedicated correction of individual finalized postpartum
  measurements is not implemented
- Full clinical validation and production deployment review
  remain outside this implementation
