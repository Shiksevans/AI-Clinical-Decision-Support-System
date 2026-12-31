"""Expand synthetic medication catalogue."""
from alembic import op
revision="fm228124f504"
down_revision="ph228124f503"
branch_labels=depends_on=None
def change(rule):
    op.drop_constraint("ck_demo_medication","ward_medication_log",type_="check")
    op.create_check_constraint("ck_demo_medication","ward_medication_log",rule)
def upgrade():
    change("simulation_only AND seq>0 AND length(trim(author))>0 AND length(trim(note))>0\n      AND kind IN ('order','allergy','retract','given','withheld','refused','missed','cancelled')\n      AND ((kind IN ('order','allergy') AND target IS NULL AND coalesce(length(trim(agent)),0)>0)\n         OR (kind NOT IN ('order','allergy') AND target IS NOT NULL AND agent IS NULL))\n      AND ((kind='order' AND agent IN ('Amoxicillin', 'Ampicillin', 'Azithromycin', 'Cefalexin', 'Ceftriaxone', 'Ciprofloxacin', 'Doxycycline', 'Gentamicin', 'Metronidazole', 'Vancomycin', 'Paracetamol', 'Ibuprofen', 'Diclofenac', 'Fluconazole', 'Nystatin', 'Aciclovir', 'Oseltamivir', 'Amlodipine', 'Enalapril', 'Losartan', 'Metformin', 'Gliclazide', 'Ondansetron', 'Metoclopramide', 'Cetirizine', 'Loratadine', 'Omeprazole', 'Pantoprazole', 'Salbutamol', 'Ipratropium', 'Demo A', 'Demo B', 'Demo C', 'Demo D') AND quantity IS NOT NULL AND quantity BETWEEN 1 AND 999\n            AND coalesce(length(trim(route)),0)>0 AND due IS NOT NULL)\n         OR (kind<>'order' AND quantity IS NULL AND route IS NULL AND due IS NULL))")
def downgrade():
    change("simulation_only AND seq>0 AND length(trim(author))>0 AND length(trim(note))>0\n      AND kind IN ('order','allergy','retract','given','withheld','refused','missed','cancelled')\n      AND ((kind IN ('order','allergy') AND target IS NULL AND coalesce(length(trim(agent)),0)>0)\n         OR (kind NOT IN ('order','allergy') AND target IS NOT NULL AND agent IS NULL))\n      AND ((kind='order' AND agent IN ('Demo A','Demo B','Demo C','Demo D') AND quantity IS NOT NULL AND quantity BETWEEN 1 AND 999\n            AND coalesce(length(trim(route)),0)>0 AND due IS NOT NULL)\n         OR (kind<>'order' AND quantity IS NULL AND route IS NULL AND due IS NULL))")
