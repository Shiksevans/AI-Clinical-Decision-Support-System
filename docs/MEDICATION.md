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

## Block 26B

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
