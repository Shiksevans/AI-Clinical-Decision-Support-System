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
