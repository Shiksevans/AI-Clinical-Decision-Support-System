# WardLight AI

### AI-Powered Clinical Decision Support System

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-18-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)
![Scikit Learn](https://img.shields.io/badge/Scikit--Learn-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-150458?style=for-the-badge&logo=pandas&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-013243?style=for-the-badge&logo=numpy&logoColor=white)

![API Version](https://img.shields.io/badge/API_Version-0.8.0-blue)
![API Operations](https://img.shields.io/badge/API_Operations-32-success)
![Model Version](https://img.shields.io/badge/ML_Model-1.1.0-purple)
![Status](https://img.shields.io/badge/Status-Active_Development-orange)
![Environment](https://img.shields.io/badge/Environment-Simulation_Only-red)

WardLight AI is a healthcare informatics and machine learning portfolio project that explores how structured patient information, explainable clinical rules, early warning scores and anomaly detection can support clinical information review.

The project combines backend engineering, relational databases, clinical workflow modelling, automated testing and machine learning evaluation.

> [!IMPORTANT]
> WardLight AI is an educational simulation using synthetic data.
> It has not been clinically validated and must not be used for diagnosis, treatment, patient monitoring or real-world clinical decisions.

---

## Table of Contents

- [Project Overview](#project-overview)
- [Core Features](#core-features)
- [System Architecture](#system-architecture)
- [Technology Stack](#technology-stack)
- [Clinical Workflow](#clinical-workflow)
- [Database Architecture](#database-architecture)
- [Machine Learning](#machine-learning)
- [Model Performance](#model-performance)
- [Evaluation Visualizations](#evaluation-visualizations)
- [Project Structure](#project-structure)
- [Installation](#installation)
- [API Documentation](#api-documentation)
- [Automated Testing](#automated-testing)
- [Clinical Safety and Limitations](#clinical-safety-and-limitations)
- [Development Roadmap](#development-roadmap)
- [Author](#author)

---

## Project Overview

Healthcare professionals work with large amounts of patient information, including vital signs, medical histories, clinical observations and reference guidelines.

WardLight AI explores how software can organize this information and make the reasoning behind automated alerts easier to inspect.

The system currently supports:

- Structured patient information management.
- Timestamped clinical observations.
- Automated vital-sign flags.
- Explainable rule-based alerts.
- NEWS2 assessment calculations.
- Historical observation retrieval.
- Clinical guideline management.
- Machine learning anomaly detection.
- Model evaluation and threshold calibration.
- Automated software testing.

The machine learning component currently operates as an offline evaluation pipeline. Integration with the clinical API is planned.

---

## Core Features

### Patient Management

- Patient registration.
- Automatic medical record number generation.
- UUID-based patient identification.
- Demographic information management.
- Medical history and allergy recording.
- Patient search and filtering.
- Pagination and sorting.
- Partial record updates.
- Patient deactivation and reactivation.
- Database integrity constraints.

### Clinical Observations

The observation module records the following measurements.

| Measurement | Unit |
|---|---|
| Heart rate | bpm |
| Respiratory rate | breaths/min |
| Oxygen saturation | % |
| Systolic blood pressure | mmHg |
| Diastolic blood pressure | mmHg |
| Body temperature | °C |
| Supplemental oxygen | Boolean |
| Consciousness | ACVPU |
| Observation time | Timestamp |

Additional capabilities include observation history, latest observation retrieval, clinical notes and trend endpoints.

### Automated Clinical Alerts

The rule engine evaluates supported measurements against configurable demonstration rules.

Each generated alert can include:

- Rule identifier.
- Rule version.
- Alert category.
- Display severity.
- Measured value.
- Measurement unit.
- Trigger condition.
- Human-readable explanation.
- Reference source.
- Acknowledgement status.

The alert management module supports retrieval, filtering, acknowledgement and dashboard statistics.

### NEWS2 Scoring

WardLight AI includes a software implementation of National Early Warning Score 2 concepts.

Implemented capabilities include:

- Component-level score calculations.
- Aggregate score calculation.
- Oxygen saturation scale selection.
- Supplemental oxygen assessment.
- Consciousness assessment.
- Eligibility safeguards.
- Historical assessment storage.
- Assessment retrieval.
- Score trend endpoints.

The implementation is intended for software experimentation and requires independent clinical review.

### Clinical Guidelines Reference Library

The reference library supports structured storage and management of clinical guideline records.

- Guideline creation.
- Reference searching.
- Version management.
- Review tracking.
- Activation and retirement workflows.
- International healthcare references.
- Kenyan healthcare references.
- Database integrity constraints.

Seeded references remain subject to review before any operational use.

---

## System Architecture

```mermaid
flowchart TD
    A[API Client / Swagger UI] --> B[FastAPI Backend]

    B --> C[Patient Management]
    B --> D[Clinical Observations]
    B --> E[Guideline Library]
    B --> F[Alert Management]

    D --> G[Clinical Rule Engine]
    D --> H[NEWS2 Scoring Engine]

    G --> I[Clinical Alerts]
    H --> J[NEWS2 Assessments]

    C --> K[(PostgreSQL)]
    D --> K
    E --> K
    F --> K
    I --> K
    J --> K

    L[Synthetic Dataset] --> M[Isolation Forest]
    M --> N[Threshold Calibration]
    N --> O[Model Evaluation]
    O --> P[Evaluation Charts]

    N -. Planned integration .-> B
```

The backend separates API routing, request validation, business logic and database persistence.

The machine learning pipeline is independently trained and evaluated using synthetic observations.

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Backend and machine learning |
| FastAPI | REST API development |
| PostgreSQL | Relational database |
| SQLAlchemy | Object-relational mapping |
| Alembic | Database migrations |
| Pydantic | Request and response validation |
| Scikit-learn | Machine learning |
| Pandas | Data manipulation |
| NumPy | Numerical computation |
| Matplotlib | Evaluation visualizations |
| Seaborn | Statistical visualizations |
| Joblib | Model persistence |
| Uvicorn | ASGI application server |
| Unittest | Automated testing |
| Git and GitHub | Version control |

### Planned Technologies

| Technology | Purpose |
|---|---|
| React | Interactive clinical dashboard |
| Streamlit | Machine learning analytics |
| Docker | Containerized deployment |
| GitHub Actions | Continuous integration |

---

## Clinical Workflow

```mermaid
flowchart TD
    A[Register Synthetic Patient] --> B[Record Vital Signs]
    B --> C[Validate Observation]
    C --> D[Evaluate Enabled Clinical Rules]
    C --> E[Calculate NEWS2 When Eligible]
    D --> F{Rule Triggered?}
    F -->|Yes| G[Generate Explainable Alert]
    F -->|No| H[Store Observation]
    G --> H
    E --> I[Store NEWS2 Assessment]
    H --> J[Review Patient History]
    I --> J
    G --> K[Alert Review and Acknowledgement]
```

This workflow demonstrates how structured measurements can move through validation, rule evaluation, persistence and review.

---

## Database Architecture

WardLight AI uses PostgreSQL with SQLAlchemy models and Alembic migrations.

### Main Database Tables

| Table | Responsibility |
|---|---|
| `patients` | Patient demographics and medical history |
| `clinical_observations` | Timestamped vital signs |
| `clinical_alerts` | Explainable alert records |
| `news2_assessments` | Historical NEWS2 assessments |
| `clinical_guidelines` | Versioned medical references |
| `alembic_version` | Database migration tracking |

### Conceptual Entity Relationships

```mermaid
erDiagram
    PATIENTS ||--o{ CLINICAL_OBSERVATIONS : has
    PATIENTS ||--o{ CLINICAL_ALERTS : receives
    PATIENTS ||--o{ NEWS2_ASSESSMENTS : has
    CLINICAL_OBSERVATIONS ||--o{ CLINICAL_ALERTS : generates
    CLINICAL_OBSERVATIONS ||--o{ NEWS2_ASSESSMENTS : supports
```

Database integrity is supported through primary keys, foreign keys, uniqueness constraints and measurement validation.

---

## Machine Learning

### Isolation Forest Anomaly Detection

WardLight AI uses Scikit-learn's Isolation Forest algorithm to identify unusual combinations of synthetic vital signs.

The model learns measurement patterns from a generated reference population and assigns anomaly scores to observations.

Higher anomaly scores indicate observations that are more unusual relative to the synthetic training distribution.

Anomaly scores do not represent disease probabilities.

### Input Features

| Feature | Description |
|---|---|
| `heart_rate` | Heart rate |
| `respiratory_rate` | Respiratory rate |
| `oxygen_saturation` | Oxygen saturation |
| `systolic_bp` | Systolic blood pressure |
| `diastolic_bp` | Diastolic blood pressure |
| `temperature_c` | Body temperature |

### Dataset Composition

| Dataset property | Value |
|---|---:|
| Total observations | 10,000 |
| Training observations | 8,000 |
| Testing observations | 2,000 |
| Unshifted test observations | 1,800 |
| Artificially shifted test observations | 200 |
| Input features | 6 |
| Training seed | 42 |
| Calibration seed | 43 |
| Calibration observations | 8,000 |

The dataset generator produces reproducible synthetic observations.

Artificial shifts are introduced into selected test observations through changes in heart rate, respiratory rate and oxygen saturation.

The training partition contains no injected shifts.

One identical combination of rounded measurements was observed across the training and testing partitions.

### Model Configuration

| Parameter | Value |
|---|---|
| Algorithm | Isolation Forest |
| Number of estimators | 200 |
| Contamination | Auto |
| Random state | 42 |
| Original model version | 1.0.0 |
| Calibrated model version | 1.1.0 |
| Default threshold | 0.500000 |
| Calibrated threshold | 0.545762 |
| Experimental calibration target | 5% |
| Model storage | Joblib |

### Machine Learning Pipeline

```mermaid
flowchart LR
    A[Synthetic Data] --> B[Feature Selection]
    B --> C[Isolation Forest]
    C --> D[Calibration]
    D --> E[Evaluation]
    E --> F[Visualizations]
    D --> G[Model Persistence]
```

The threshold is calculated using a separately generated synthetic calibration dataset.

The default and calibrated decision thresholds are evaluated against the same synthetic test observations.

---

## Model Performance

### Original vs Calibrated Model

| Metric | Original | Calibrated |
|---|---:|---:|
| True positives | 200 | 194 |
| True negatives | 1,508 | 1,703 |
| False positives | 292 | 97 |
| False negatives | 0 | 6 |
| Precision | 40.65% | 66.67% |
| Recall | 100.00% | 97.00% |
| F1 score | 57.80% | 79.02% |
| False positive rate | 16.22% | 5.39% |

### Ranking Performance

| Metric | Result |
|---|---:|
| ROC-AUC | 0.9930 |
| Average precision | 0.9306 |

### Calibration Findings

Threshold calibration produced the following changes on the synthetic test dataset.

- Reduced false positives from 292 to 97.
- Reduced false positives by approximately 66.78%.
- Improved precision from 40.65% to 66.67%.
- Improved the F1 score from 57.80% to 79.02%.
- Retained detection of 194 out of 200 injected shifts.
- Introduced six missed shifts.

The results demonstrate the trade-off between detecting unusual observations and reducing false-positive flags.

> [!WARNING]
> These metrics describe performance on a synthetic benchmark with deliberately injected measurement shifts.
> They do not establish clinical accuracy, patient safety or performance on real-world hospital data.

---

## Evaluation Visualizations

### 1. Confusion Matrix

The confusion matrix summarizes classification outcomes using the calibrated threshold.

![Calibrated confusion matrix](docs/images/01_confusion.png)

### 2. ROC Curve

The receiver operating characteristic curve illustrates discrimination across different score thresholds.

![ROC curve](docs/images/02_roc.png)

### 3. Precision-Recall Curve

The precision-recall curve illustrates the relationship between detection sensitivity and prediction precision.

![Precision-recall curve](docs/images/03_precision_recall.png)

### 4. Anomaly Score Distribution

The score distribution compares synthetic observations with and without injected shifts.

![Anomaly score distribution](docs/images/04_scores.png)

### 5. Threshold Calibration Comparison

The comparison highlights the reduction in false positives and the corresponding increase in missed shifts.

![Threshold comparison](docs/images/05_comparison.png)

### 6. Threshold Sensitivity

The sensitivity chart illustrates how precision and recall change across anomaly score thresholds.

![Threshold sensitivity](docs/images/06_sensitivity.png)

---

## Project Structure

```text
clinical-cdss/
├── app/
│   ├── ml/
│   │   ├── dataset.py
│   │   ├── train.py
│   │   ├── calibrate.py
│   │   └── visualize.py
│   ├── models/
│   │   ├── patient.py
│   │   ├── observation.py
│   │   ├── alert.py
│   │   ├── news2.py
│   │   └── guideline.py
│   ├── routers/
│   ├── schemas/
│   ├── services/
│   ├── seeds/
│   ├── database.py
│   └── main.py
├── docs/
│   └── images/
├── migrations/
│   └── versions/
├── tests/
├── alembic.ini
├── check_database.py
├── requirements.txt
├── test_api.py
└── README.md
```

Locally generated datasets and trained model artifacts are excluded from version control.

---

## Installation

### Prerequisites

- Python 3.12
- PostgreSQL
- Git
- PyCharm or another Python IDE

The following commands use Windows PowerShell.

### 1. Clone the repository

```powershell
git clone https://github.com/Shiksevans/AI-Clinical-Decision-Support-System.git
```

```powershell
cd AI-Clinical-Decision-Support-System
```

### 2. Create a virtual environment

```powershell
py -3.12 -m venv .venv
```

### 3. Install dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 4. Configure PostgreSQL

Create a local development database and a dedicated application role using PostgreSQL.

Example database name:

```text
clinical_cdss
```

Example application role:

```text
clinical_app
```

Grant the application role the database and schema privileges required for local development and migrations.

Configure the database environment variables expected by `app/database.py` in a local `.env` file.

Keep credentials outside version control.

### 5. Verify database connectivity

```powershell
.\.venv\Scripts\python.exe check_database.py
```

### 6. Apply database migrations

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Verify migration status.

```powershell
.\.venv\Scripts\python.exe -m alembic current
```

```powershell
.\.venv\Scripts\python.exe -m alembic check
```

### 7. Start the API server

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Open the interactive API documentation.

- [Swagger UI](http://127.0.0.1:8000/docs)
- [ReDoc](http://127.0.0.1:8000/redoc)
- [Health Check](http://127.0.0.1:8000/health)

---

## Running the Machine Learning Pipeline

Run the following commands sequentially in a fresh development workspace.

### Generate synthetic observations

```powershell
.\.venv\Scripts\python.exe -m app.ml.dataset
```

### Train the Isolation Forest model

```powershell
.\.venv\Scripts\python.exe -m app.ml.train
```

### Calibrate the anomaly threshold

```powershell
.\.venv\Scripts\python.exe -m app.ml.calibrate
```

### Generate evaluation charts

```powershell
.\.venv\Scripts\python.exe -m app.ml.visualize
```

### Generated Artifacts

| Artifact | Description |
|---|---|
| `data/wardlight_synthetic_v1.csv` | Synthetic dataset |
| `data/isolation_v1.joblib` | Original trained model |
| `data/isolation_v1_1.joblib` | Model and calibrated threshold |
| `data/charts/` | Generated evaluation charts |

Only load trusted model artifacts generated through the project's training pipeline.

---

## API Documentation

WardLight AI currently exposes 32 documented API operations through FastAPI.

### API Modules

| Module | Capabilities |
|---|---|
| System | Health checks and application information |
| Patients | Registration, retrieval and searching |
| Patient Management | Updates, deactivation and reactivation |
| Observations | Recording, history and trends |
| Clinical Alerts | Alert retrieval and acknowledgement |
| NEWS2 | Risk assessment history and scoring |
| Guidelines | Reference management and review |

### Example Patient Registration

```json
{
    "first_name": "Test",
    "last_name": "Kamau",
    "date_of_birth": "1990-05-15",
    "sex": "Male",
    "blood_group": "O+",
    "allergies": "Penicillin",
    "medical_history": "Synthetic medical history"
}
```

### Example Synthetic Observation

```json
{
    "heart_rate": 82,
    "respiratory_rate": 18,
    "oxygen_saturation": 98,
    "systolic_bp": 120,
    "diastolic_bp": 80,
    "temperature_c": 36.7,
    "supplemental_oxygen": false,
    "consciousness": "A",
    "notes": "Synthetic observation for software testing."
}
```

Use the interactive Swagger documentation to inspect request parameters, eligibility options, response schemas and available endpoints.

---

## Automated Testing

The project includes automated tests covering:

- Application health checks.
- Patient registration.
- Request validation.
- Database integrity.
- Patient retrieval.
- Searching and pagination.
- Sorting and filtering.
- Patient record management.
- Clinical observation validation.
- Clinical alert creation.
- Rule engine boundaries.
- NEWS2 calculations.
- Clinical guideline management.
- Synthetic dataset generation.
- Machine learning training.
- Threshold calibration.
- Model persistence.
- Visualization generation.

### Run the complete test suite

Use a dedicated development or test database containing fictional records only.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -v
```

### Run machine learning tests

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_ml_dataset tests.test_ml_training tests.test_ml_calibration tests.test_ml_visualization -v
```

### Run clinical scoring tests

```powershell
.\.venv\Scripts\python.exe -m unittest tests.test_news2 tests.test_alert_rules -v
```

---

## Clinical Safety and Limitations

WardLight AI is a software engineering and healthcare informatics demonstration.

Current limitations include:

- Exclusive use of synthetic patient data.
- No independent clinical validation.
- No prospective hospital evaluation.
- No verified diagnostic performance.
- No regulatory approval.
- Incomplete production authentication and authorization.
- No demonstrated generalization to real patient populations.
- Artificially generated anomaly labels.
- Limited coverage of possible physiological patterns.
- Previous examination of the synthetic test benchmark during development.

Clinical rule explanations and anomaly scores must be interpreted within the simulation environment.

Real-world deployment would require clinical governance, independent validation, privacy protections, security assessments and applicable regulatory review.

---

## Development Roadmap

### Phase 1 — Backend Foundation

- [x] FastAPI application structure
- [x] PostgreSQL integration
- [x] SQLAlchemy models
- [x] Alembic migrations
- [x] Automated testing infrastructure

### Phase 2 — Patient Management

- [x] Patient registration
- [x] Patient retrieval
- [x] Search and filtering
- [x] Sorting and pagination
- [x] Patient record updates
- [x] Deactivation and reactivation

### Phase 3 — Clinical Decision Support

- [x] Vital-sign recording
- [x] Observation history
- [x] Clinical trend endpoints
- [x] Explainable alert rules
- [x] Automatic alert generation
- [x] Alert acknowledgement workflow
- [x] NEWS2 scoring
- [x] Clinical guideline library

### Phase 4 — Machine Learning

- [x] Synthetic dataset generation
- [x] Isolation Forest training
- [x] Model persistence
- [x] Model evaluation
- [x] Threshold calibration
- [x] Evaluation visualizations
- [ ] Feature-level anomaly explanations
- [ ] Machine learning inference API
- [ ] AI assessment persistence
- [ ] Similar observation retrieval
- [ ] Independent benchmark evaluation

### Phase 5 — User Interfaces

- [ ] React clinical dashboard
- [ ] Patient registration interface
- [ ] Clinical observations interface
- [ ] Interactive vital-sign charts
- [ ] Clinical alert dashboard
- [ ] Guideline search interface
- [ ] Streamlit analytics dashboard

### Phase 6 — Security and Deployment

- [ ] User authentication
- [ ] Role-based access control
- [ ] Audit logging
- [ ] Security testing
- [ ] Docker containerization
- [ ] Continuous integration
- [ ] Demonstration deployment

---

## Skills Demonstrated

| Domain | Skills |
|---|---|
| Healthcare Informatics | Clinical workflows and structured observations |
| Backend Engineering | REST APIs, validation and service architecture |
| Database Engineering | Relational modelling, constraints and migrations |
| Machine Learning | Anomaly detection and threshold calibration |
| Data Science | Synthetic data generation and statistical evaluation |
| Explainability | Rule-based reasoning and trigger explanations |
| Data Visualization | Matplotlib and Seaborn |
| Software Quality | Automated testing and reproducibility |
| Version Control | Incremental Git-based development |

---

## Author

### Evans Shikutwa

Healthcare Informatics | Python Development | Machine Learning

**GitHub:** [@Shiksevans](https://github.com/Shiksevans)

**Project:** [WardLight AI](https://github.com/Shiksevans/AI-Clinical-Decision-Support-System)

---

*WardLight AI is an independent educational portfolio project exploring the intersection of healthcare informatics, software engineering and artificial intelligence.*

**Synthetic data only. Educational simulation. No clinical use.**