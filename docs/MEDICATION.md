# Simulation medication chart

Select Wards & Units, a ward, Nursing station and Medication chart for outstanding tasks.
Select a patient for their chart, allergy history, printout or new entry. Use synthetic information only.
Orders have one future slot in Nairobi time, a fictional label, integer demo units and a simulated route.
Overdue is based on the browser clock. Refresh after changes. A delayed order does not automatically
become missed. The author is typed text, not an authenticated identity. Status timestamps are server
recording times. Enter simulated retrospective details in the note if needed. No prescribing advice,
allergy matching, drug interaction checking, automatic administration or real medicines.

Corrections point at the latest status. Cancelled slots are terminal. Cancel and replace an incorrect
order. Retract an incorrect allergy with a reason. All earlier entries remain in Admissions → History.
Orders follow transfers and leave the active roster on discharge. Allergy documentation is patient-wide.
The chart printout is the last loaded snapshot. No real patient data or clinical use.

## Block 26C

Local synthetic training only. The installer creates Doctor and Nurse keys under
WardLight_Training in the Windows user profile. Anyone with access to that profile
can use both roles. They authorize medication writes only. Read access and other
hospital features do not require these keys. Author names refer to training roles.
Keep the keys private. Do not publish the configuration.

Select a patient in Nursing station and open Medication chart. New order supports
up to 48 fictional slots per submission. Enter the first future time in Nairobi time.
Modify replaces outstanding slots immediately. Hold and discontinue cancel outstanding
slots, including overdue entries. Resume starts fresh slots. Renew appends after the
last scheduled slot. Prior outcomes remain in the medication log. The displayed
schedule describes the latest batch. Review all individual times below.
A nurse acknowledges the latest change and records outcomes. Acknowledgement is
documentary and does not block entries. A doctor reconciles by comparing the list
with simulated records and recording findings. This does not change the orders.

## Simulation dispensing

Medications in the sidebar opens Doctor, Pharmacy and Nurse workspaces. Pick an admitted patient.
Use a fictional medication, product form, demo units per dose, route, start time and schedule.
Recurring duration starts at the first dose and excludes the end time. One issue covers one
scheduled dose in full. Pharmacist key required. The issue record includes batch, time and actor.
A transfer updates the queue. A cancelled slot cannot authorize a new order. Cancellation
does not reverse a prior issue. Inventory and physical returns are outside this simulator.
The Nurse key can record Given only for an issued dose. No real dispensing, patient use or
automated clinical checks. The chart records submission time. Roles are shared training keys
on one Windows profile. Read access is local and unrestricted.

## Training catalogue

Select a class or search the generic name. Manually choose a product form, whole amount
(1 to 999), unit and route. BD uses two explicitly chosen EAT times per day for up to
24 days. No defaults for drug, dose, route or BD times on new named orders.
This illustrative list is not a validated formulary. No dose, allergy or interaction
checks. Never use with real patients. Older demo records retain their demo units.

## Simulation units and collection
All 28 locations appear in Medications, including empty units. Dental, ENT, ophthalmology,
renal/dialysis, physiotherapy and general outpatient use visit spaces. Day observation
retains its previous classification. Visits share movement history and exclusive location
allocation with admissions. End one encounter before changing care type.
Under Pharmacy, dispense then choose Dispensed and confirm collection per slot.
Collection is final and separate from administration. Close visits after resolving
orders. Outstanding slots leave the active queue on closure. No inventory or billing.
