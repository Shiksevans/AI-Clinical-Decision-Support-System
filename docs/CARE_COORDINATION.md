# Simulation care coordination

Open Wards & Units and expand Care coordination to search open entries across all units. Refresh the queue after making changes. Select the patient and use Patient overview → Care coordination. Choose a workflow to see current entries, create a record, update status or review signed history. Save before navigating away. Reload any already open chart tabs to see new notes.

- Ward round requires a current stay or visit. A doctor records the participants, findings, actions, owner and review plan. Reviewed rounds can be updated again or closed. Documented actions do not create nursing tasks.
- Specialist referrals are internal documentation. A doctor can request, accept, decline, document the consultation and close. The app does not contact anyone.
- Emergency triage starts in an ED bed. Nurse and Doctor training keys allow initial documentation and reassessment. Seen and Closed require Doctor. After a move, close the old record separately. The category is entered manually. Queue order does not determine clinical priority.
- Outpatient appointments use Nairobi time. Doctor or Administrator can book, reschedule, record arrival, mark missed or cancel. Doctor records consultation and completion. Exact start times are checked for the same patient or provider name across open bookings. These checks do not cover overlapping durations, provider aliases or room availability. Check-in and bed movements are separate.

Entries use the existing doctor_notes table, including triage and scheduling. The signer field preserves the training role. Updates create signed versions with reasons. Terminal states leave the queue and remain in chart history. No automatic orders, alerts, notifications or external bookings. For fictional patients only.
