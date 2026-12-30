# Family follow-ups

Open a completed simulated delivery and expand postpartum monitoring. The board groups the mother and each current live birth for that delivery. Refresh after care changes. Status and time filters reflect the last load in East Africa Time. The initial date comes from the active discharge. No appointment is created before discharge.

Schedule a future time, reschedule, cancel or record attendance with visit notes. The attendance timestamp is the save time. Early attendance is allowed. A due appointment becomes overdue on refresh. A missed visit requires manual confirmation. After a missed, cancelled or completed appointment, schedule a new one to continue the same history. Each discharge has one current appointment at most.

Use Preview follow-up for an individual printable history. Only the selected person is included. Corrections that replace a discharge start a separate history. Former events remain stored but are excluded from the active board. No messages or external calendar bookings are made. Recorder names are self-reported.

Revision fu228124e201 adds family_followups. The API locks the delivery and checks the active discharge, version and retry identity. Triggers reject updates and deletes. Downgrade requires an empty table. The installer tests isolated clusters only. The application database needs this revision before use.
