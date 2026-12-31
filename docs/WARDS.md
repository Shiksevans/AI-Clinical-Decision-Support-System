# Wards and admissions

Simulation only. Use synthetic records exclusively. No role enforcement or clinical placement rules.
Select Wards & Units, filter by department, open a unit, then select a patient name for their chart.
Admissions lists registered patients, including people without a bed. Select Admit, Transfer or
Discharge, enter a reason and recorder, review the destination and confirm. Refresh after conflicts.
A discharge releases the bed. Movement history remains accessible through Admissions.

The 15 units have fictional capacities. The Block 23 installer adds sample placements once for
eligible Block 22 patients at migration time. It leaves existing patient and care records intact.
Ward movement and care plan events are independent. Care discharge does not automatically release
a bed. Counts include initial placements and use Nairobi calendar dates. Alert totals reflect
stored OPEN alerts where supported. A name entered by the recorder is not an authenticated identity.

PostgreSQL serializes changes per patient and enforces one patient per bed and one bed per patient.
The simulation API uses a request UUID and a version for each movement. Downgrade requires empty
movement and occupancy tables. Never remove history to force a downgrade.

## Bed management

Run Start_WardLight.cmd from the project root. Local servers use available loopback ports.
Keep the launcher open. Ctrl+C stops its own servers. Use synthetic data only.
Select a ward to open its bed map. Select an occupant name to open the chart.
Select a vacant bed to mark it available, cleaning, reserved or under maintenance.
Reserved is an administrative hold without a named patient. Release before use.
Transfer and discharge release the old bed immediately. Cleaning must be selected manually.
Use Refresh beds for a current snapshot before printing. Handover covers all occupants
of the selected ward, even when the patient list is filtered. It excludes clinical advice.
Registration opens Admissions with the new MRN. Admission is a separate confirmed action.
Bed changes are recorded in an append-only PostgreSQL table. A populated event table
prevents downgrade. Never delete events to bypass the guard.
