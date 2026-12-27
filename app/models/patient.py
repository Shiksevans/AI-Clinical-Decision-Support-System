import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    String,
    Text,
    Uuid,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Patient(Base):
    """Patient demographic and medical information."""

    __tablename__ = "patients"

    __table_args__ = (
        CheckConstraint(
            "length(trim(first_name)) > 0",
            name="ck_patient_first_name",
        ),
        CheckConstraint(
            "length(trim(last_name)) > 0",
            name="ck_patient_last_name",
        ),
        CheckConstraint(
            "length(trim(medical_record_number)) > 0",
            name="ck_patient_mrn",
        ),
        CheckConstraint(
            "blood_group IN "
            "('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')",
            name="ck_patient_blood_group",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid.uuid4,
    )

    medical_record_number: Mapped[str] = mapped_column(
        String(30),
        unique=True,
        nullable=False,
    )

    first_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
    )

    last_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )

    date_of_birth: Mapped[date] = mapped_column(
        Date,
        nullable=False,
    )

    sex: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
    )

    phone_number: Mapped[str | None] = mapped_column(
        String(25),
        nullable=True,
    )

    blood_group: Mapped[str | None] = mapped_column(
        String(3),
        nullable=True,
    )

    allergies: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    medical_history: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=true(),
        nullable=False,
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    @property
    def age(self) -> int:
        """Calculate age from the patient's date of birth."""

        today = date.today()

        return (
            today.year
            - self.date_of_birth.year
            - (
                (today.month, today.day)
                < (self.date_of_birth.month, self.date_of_birth.day)
            )
        )

    @property
    def full_name(self) -> str:
        """Return the patient's full name."""

        return f"{self.first_name} {self.last_name}"

    def __repr__(self) -> str:
        return f"<Patient id={self.id}>"