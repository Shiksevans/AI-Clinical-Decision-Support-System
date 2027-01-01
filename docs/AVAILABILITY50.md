# Stock availability · Simulation only

Open Medications → Doctor → New order or use the patient prescription workspace. The medicine list summarizes stock across packs. Select the exact form, amount and unit to see matching availability. No dose conversion or substitution is performed. Each scheduled dose uses one matching pack. Renew and resume use the saved product.

Availability and batch selectors refresh every 30 seconds while mounted, on window focus and after a local inventory change. The original ledger is a snapshot refreshed separately. Missing stock data means unknown. A registered product with no remaining units is out of stock. Remaining expired batches alone show Expired. Lots remain usable on their expiry date in Nairobi.

A schedule estimate allocates earliest-expiring matching lots first, breaking ties by batch code. Coverage considers the planned Nairobi date of each dose. The estimate excludes competing orders, future restocks and price changes. It does not reserve inventory, block prescribing or calculate treatment recommendations. Only actual managed dispensing records a charge.

In Pharmacy or Wards & Units, open Pharmacy stock · Supplies · Equipment. Counts are per registered medicine pack or supply label. Register distinct sizes of supplies with distinct names. Minimum is the highest configured threshold across batches of that product. Expiry windows are cumulative and include positive quantities only. Reorder is a printable filtered list, not a purchase transaction.
