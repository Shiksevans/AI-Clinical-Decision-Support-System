# Neonatal monitoring

Use synthetic data only. Each history belongs to one registered newborn and birth outcome. Open delivery, select the newborn, then open Newborn monitoring. Use the date controls to restrict the report to inclusive East Africa calendar dates. Preview newborn report includes all matching pages and measurements regardless of the selected trend. Choose Print or save PDF in the preview.

Apgar entries preserve component values and totals including zero. Timestamps use that infant’s birth time. This feature provides no clinical interpretation or recommendations. Reports are snapshots. Refresh history before exporting changes.

The neonatal integration suite uses a temporary PostgreSQL cluster. Its optional browser callback runs after synthetic twin observations and before correction checks. The migration is ne228124d901. Application database deployment is separate.

## Growth and feeding

Select a card to plot individual observations. Changes compare the latest entry with the earliest available measurement in the selected EAT dates. The baseline may differ from birth weight. Percentages are omitted for zero baselines. Equal start and end timestamps suppress change. Missing values are excluded and recorded zero amounts are retained.

Enter individual amounts once per event. Oral intake, enteral intake, urine, stool and breastfeeding duration are summed separately over the selected dates. These totals do not imply complete coverage or fluid balance. Preview newborn report includes the period summary and all matching history pages. No percentile, diagnosis or treatment advice is generated.
