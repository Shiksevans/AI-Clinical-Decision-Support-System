# Neonatal monitoring

Use synthetic data only. Each history belongs to one registered newborn and birth outcome. Open delivery, select the newborn, then open Newborn monitoring. Use the date controls to restrict the report to inclusive East Africa calendar dates. Preview newborn report includes all matching pages and measurements regardless of the selected trend. Choose Print or save PDF in the preview.

Apgar entries preserve component values and totals including zero. Timestamps use that infant’s birth time. This feature provides no clinical interpretation or recommendations. Reports are snapshots. Refresh history before exporting changes.

The neonatal integration suite uses a temporary PostgreSQL cluster. Its optional browser callback runs after synthetic twin observations and before correction checks. The migration is ne228124d901. Application database deployment is separate.

## Growth and feeding

Select a card to plot individual observations. Changes compare the latest entry with the earliest available measurement in the selected EAT dates. The baseline may differ from birth weight. Percentages are omitted for zero baselines. Equal start and end timestamps suppress change. Missing values are excluded and recorded zero amounts are retained.

Enter individual amounts once per event. Oral intake, enteral intake, urine, stool and breastfeeding duration are summed separately over the selected dates. These totals do not imply complete coverage or fluid balance. Preview newborn report includes the period summary and all matching history pages. No percentile, diagnosis or treatment advice is generated.

## Care and discharge

Simulation only. Admission starts a care history for one current newborn registration. Record notes, feeding or a change of location before discharge. Enter the discharge plan, destination and optional follow-up time in EAT. Dates are local records only and send no reminders. Care status does not deactivate the patient or prevent separate observation recording.

Correct the latest active entry by giving a reason, then enter its replacement. Earlier errors require reversing later entries in order. History retains all versions. Discharge reports include active entries only. A corrected newborn link cannot be used for current care. Recorder names are self-reported. This is not a clinical authorization or appointment system.

Revision nc228124e001 adds neonatal_care. API validation and row locks enforce event sequence and ownership. Database triggers reject edits and deletes. Downgrade requires an empty table. The installer migrates temporary clusters only.

## Maternal recovery and family overview

For a completed simulation delivery, open postpartum monitoring. Use the observation form for maternal pulse, uterine tone, vaginal bleeding and lochia. Start postnatal care to document the location. Enter recovery and breastfeeding support notes, transfers and a discharge plan with an optional follow-up time. Times are in East Africa Time. No appointments or reminders are sent.

The family snapshot shows each current live birth by birth order. Reload care after newborn changes. Each person's discharge is independent. The maternal PDF includes active care notes and plans only. Observation charts and newborn records stay separate. Correct the latest active entry with a reason before replacing it. Original entries remain in the audit trail. Invalidated deliveries are read-only.

Revision mp228124e101 adds maternal_care. The application database needs this revision before use. The installer runs migrations on isolated clusters only. The API enforces workflow transitions. Database triggers prevent ordinary edits and deletes. Self-reported recorder names are not authenticated identities.
