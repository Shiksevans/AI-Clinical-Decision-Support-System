# Ward overview

Open Maternity, then Open overview. The read-only snapshot covers all simulated families. It is independent of the selected patient. Search by the first 12 hexadecimal characters of an episode or delivery UUID, person label, stage or status. Short references are display aids only and may collide.

One maternal row represents an active pregnancy without a current delivery or one current delivery episode. These are episode counts, not unique patient counts. Active labour counts in-progress deliveries only. Deliveries counts completed maternal rows. Newborn rows represent current live births including unregistered babies. Draft deliveries and pregnancies without a current delivery are distinct. Corrected deliveries are excluded. An active pregnancy may still appear after correction.

Current care uses the latest non-voided event. In care means admitted without an active discharge. Upcoming and overdue reflect the latest pending follow-up as of refresh, with overdue starting at the due time. Closed visits keep their last status until rebooking. All dates use East Africa Time. No risk interpretation or external messages.

Search and visit filters narrow the card totals. Cards overlap. The report includes all matching pages. The endpoint returns no names, medical record numbers, raw UUIDs, staff, visit notes or locations. This cross-family view is for simulated data only and adds no new authentication system. No schema changes. Requires the Block 20 database revision.
