# WardLight simulation results

Open Lab & Radiology and select Verified. Statistics cover the selected department across all loaded dates. Turnaround runs from order to verification. Previous uses the most recent earlier verified order for this patient, investigation, parameter and unit. Older revisions remain in the timeline.

Doctor and nurse workspaces poll verified notifications while open. Expand a report notification after reviewing its results. Enter the role key and acknowledge. Each role shares a single receipt per verification. These training accounts do not prove individual identity.

## Simulation templates

Edit RULES33 in app/routers/ward_admissions.py and restart to change training configuration. Rule fields in order are test, parameter, unit, sex matching the stored value or *, first and last completed year inclusive, reference lower and upper limits, critical low and high inclusive. Use non-overlapping bands and decimal strings. Age uses order date in Nairobi. No date of birth means no automatic match. The two default rules apply only to Training panel / Demo index, a fictional scale. Never use for care. Example alternate rows replacing the adult wildcard for a simulation with matching sex labels

    ("Training panel","Demo index","demo","Female",18,130,"3","9","1","11"),
    ("Training panel","Demo index","demo","Male",18,130,"4","8","2","10"),

Critical flags are evaluated on submission. Saved thresholds stay with the submitted report. No automatic medical thresholds are supplied. FBC enforces fixed units for recognized parameters. Manual ranges on other results remain available. No automated escalation or clinical advice.
