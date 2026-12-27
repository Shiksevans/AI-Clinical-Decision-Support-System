# Clinical Decision Support System

A portfolio project for exploring how healthcare workers can record observations and review explainable alerts. Use fictional data only. This project is not clinically validated.

## Milestone 1 — FastAPI foundation

Open this directory in PyCharm. Choose a Python 3.12 virtual environment. In the project terminal run

```shell
python -m pip install -r requirements.txt
python -m unittest -v
python -m uvicorn app.main:app --reload
```

Visit [the interactive API](http://127.0.0.1:8000/docs) or [the health check](http://127.0.0.1:8000/health). Stop the server with Ctrl+C.

## Planned milestones

1. Add PostgreSQL migrations and synthetic adult patient records.
2. Capture timestamped observations with units and input validation.
3. Test scoring boundaries and explain alert triggers. Keep clinical review separate from software tests.
4. Build a React ward dashboard, alert queue and guideline library.
5. Explore similar observations with scikit-learn and review aggregate metrics in Streamlit.
