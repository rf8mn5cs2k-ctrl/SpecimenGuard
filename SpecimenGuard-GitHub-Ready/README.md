# 🧪 SpecimenGuard

**AI-powered laboratory specimen monitoring, identification, error prediction and alert management.**

SpecimenGuard is an AI agent built with **IBM Bob** that follows a laboratory specimen from registration to review. It checks each specimen's identity, label and storage/transport conditions, assesses risk, raises alerts when something looks wrong, and hands uncertain cases to a human reviewer.

> ⚠️ **Educational and research prototype. Not for clinical use.** It uses simulated sensor data and demonstration thresholds that have **not** been clinically validated. It supports laboratory staff and never replaces them.

*Built for the IBM course submission by: `<team member names here>`*

---

## The problem

In a hospital laboratory, specimens (blood, urine, tissue and so on) can be mislabeled, stored at the wrong temperature, or delayed in transport. These errors are easy to miss and can compromise results. SpecimenGuard watches every specimen independently and flags problems early so that people can act on them.

## What the AI agent does

For every specimen, the agent runs this workflow:

1. Receives the specimen from the processing queue
2. Verifies identity and data completeness
3. Checks the label (QR/barcode and OCR results)
4. Checks sensor readings (temperature, humidity, transport and storage time)
5. Runs a rule-based risk analysis
6. Assigns a risk level: `low`, `medium`, `high` or `inconclusive`
7. Generates an alert when needed (duplicate open alerts are suppressed)
8. Logs every step to the audit trail
9. Waits for **human review** on uncertain or high-risk cases

Design principles: each specimen is processed independently (one failure never stops the others), the agent never invents missing data, and no external LLM API is required.

## Features

| Area | What it does |
|---|---|
| Patient and specimen registration | Validated registration with unique IDs (`SG-YYYYMMDD-XXXXXX`) |
| Label generation | QR code labels as image or PDF, plus QR decoding from uploaded images |
| Camera mode | Upload a label image to simulate scanning and quality checks |
| Sensor simulation | **Simulated** temperature and humidity readings, clearly marked as such |
| Rule-based analysis | Transparent risk assessment with explanations and recommended actions |
| AI agent | Orchestrates the full workflow, single specimen or whole queue |
| Alert center and human review | Review workflow with start and submit review steps |
| Audit trail | Every action recorded in the database |
| Dashboard | 17 Streamlit pages (overview, monitoring, history, system status and more) |

## Tech stack

Python 3.11 · Streamlit · SQLAlchemy + SQLite · pandas / NumPy · Plotly · qrcode / Pillow / ReportLab · pytest

## Project structure

```
SpecimenGuard/
├── app/                  # Streamlit dashboard
│   ├── main.py           # Entry point and navigation
│   └── pages/            # One file per dashboard page
├── core/                 # Application logic
│   ├── agent/            # The AI agent (workflow orchestration)
│   ├── analysis/         # Rule-based risk analyzer
│   ├── alerts/           # Alert and human review management
│   ├── database/         # SQLAlchemy models and operations
│   ├── labels/           # QR/barcode label generation and decoding
│   ├── queue/            # Processing queue
│   ├── registration/     # Patient and specimen registration
│   ├── sensors/          # Simulated sensor module
│   └── config.py         # Settings
├── tests/                # Automated tests
├── docs/                 # Project requirements and planning documents
├── data/, models/, notebooks/   # Reserved for future phases
├── requirements.txt
└── .env.example
```

## Getting started

**1. Clone and enter the project**
```bash
git clone <your-repository-url>
cd <repository-folder>
```

**2. Create a virtual environment (Python 3.11 recommended)**
```bash
python -m venv .venv

# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
```

**3. Install dependencies**
```bash
pip install -r requirements.txt
```

**4. (Optional) Configure environment**
```bash
cp .env.example .env      # Windows: copy .env.example .env
```
The defaults work out of the box. The SQLite database is created automatically on first run.

**5. Run the app**
```bash
streamlit run app/main.py
```
Then open the local URL Streamlit prints (usually http://localhost:8501).

### Quick demo walkthrough

1. **Patient Registration**: register a patient
2. **Specimen Registration**: create a specimen for that patient
3. **Sensor Simulation**: generate simulated readings (try an out-of-range temperature)
4. **AI Agent**: select the specimen and click *Run Agent Processing*
5. **Alert Center / Human Review**: view the generated alert and review it

### Running the tests

```bash
pip install -r requirements-dev.txt
pytest
```

The current test suite covers patient and specimen registration, input validation, ID generation, audit logging and the processing queue.

> **Optional dependency:** QR *decoding* from images uses `pyzbar`, which needs the ZBar system library on some platforms. QR generation works without it.

## Known limitations

We prefer to be transparent about what is and is not implemented:

- The agent is **rule-based**. There is no trained machine learning model yet (the ML libraries are listed as optional in `requirements.txt` for a future phase).
- Sensor data is **simulated**, and thresholds are demonstration values, not validated clinical limits.
- OCR is a **placeholder**: barcode/QR decoding is implemented, text OCR is not.
- Full **user authentication** is not enforced yet. Roles are defined but login is planned for a future phase.
- The test suite currently covers the registration and queue modules only.

## Documentation

The `docs/` folder contains the original project requirements and phase plan used to guide development with IBM Bob.

## License

`<choose a license, or remove this section>`
