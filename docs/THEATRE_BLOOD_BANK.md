# Theatre and blood bank training records

Package 3 uses the existing signed workflow history. Use fictional data only. Changes to a booking do not move beds. No automated compatibility checking, transfusion guidance, physical stock control or clinical clearance is provided.

## Theatre case

Select Patient overview → Care coordination → Theatre case. A Doctor training key signs each stage. Enter a future Nairobi start and end, patient-specific procedure and site, surgeon and room. Scheduling rejects overlapping open cases with the same patient, room or surgeon. Room and surgeon are text labels. Use consistent spelling. Reschedule before review. Record review, anaesthesia, operative findings, recovery handover and outcome. In theatre requires a current admission or visit. Recorded stages are manual simulation events independent of the scheduled clock. Use Wards & Units → Care coordination → Theatre case to see open cases in scheduled order.

## Blood bank

Each request represents one fictional unit. A Doctor creates a request. Laboratory reserves a unique SIM-BB- reference with a laboratory record. LaboratoryVerifier records verification or rejection. Laboratory records issue during an active stay. The reference remains reserved in history permanently. A return records the disposition only.

From the issued entry choose Open transfusion chart. Confirm patient, product and reference. If an existing nursing editor is open, save it and refresh the chart first. A Nurse signs one chart entry per unit, with subsequent changes through History → Amend before completion. The nursing chart alone supplies any measured fluid volume. Choose whether to count it. Completion requires signed nursing documentation. Stopped and returned are distinct recorded outcomes. Use the original signed history for closed records. Older free-text nursing records outside the SIM-BB- namespace remain independent.

Training roles share the existing simulation infrastructure. They do not establish independent real-world identities. Do not use these forms for clinical decisions.
