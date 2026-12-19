# Online Quiz & Auto-Grading System

CSAI 203 – Introduction to Software Engineering, Fall 2026, Zewail City

## Team members
| Name | Student ID | Responsibility |
| --- | --- | --- |
| Nancy Yasser Zakaria | 202400957 | Question bank and quiz authoring |
| Noureen Nabil Ibrahim | 202401291 | Accounts and courses |
| Salma Mazen AbdelRasheed | 202400078 | Dashboard, quiz taking, grading and analytics |

## Project description
A web application that replaces paper quizzes and manual grading. Instructors build
question banks (MCQ, multi-select, true/false, matching), create timed quizzes for their
courses and publish them. Students see their quizzes on a dashboard, take them with a
server-checked timer and autosave, and are graded automatically the moment they submit.

**Built with:** Python Flask, SQLite with SQLAlchemy, Flask-Login, HTML/CSS/JavaScript.
The code follows the **MVC pattern**: Models in `src/app/models`, Views (HTML templates)
in `src/app/templates`, Controllers in `src/app/controllers`.

## Repository structure
| Folder | Contents |
| --- | --- |
| `docs/` | SRS, design document, reports and testing evidence |
| `src/` | all source code (`run.py` starts the app, `seed.py` loads sample data) |
| `src/app/models/` | **Model**: database tables and their logic |
| `src/app/templates/` | **View**: HTML pages |
| `src/app/controllers/` | **Controller**: routes that connect pages and models |
| `src/app/services/` | grading logic (`grading_service.py`) |
| `tests/` | unit tests (pytest) |
| `deployment/` | configuration files (`.env.example`) |

## Setup and running
You need **Python 3** installed. Run these from the project folder
(Windows PowerShell):

```powershell
# 1. Download the project
git clone https://github.com/SalmaMazen/SWE-Project.git
cd SWE-Project

# 2. Create and turn on a virtual environment
python -m venv venv
venv\Scripts\activate

# 3. Install the required packages
pip install -r requirements.txt

# 4. Fill the database with sample data (see below)
python src/seed.py

# 5. Start the app
python src/run.py
```

Then open **http://127.0.0.1:5000** in your browser.

> On macOS/Linux, turn on the virtual environment with `source venv/bin/activate` instead.

### Run with Docker

Docker Desktop must be running. From the project folder:

```powershell
docker build -t quiz-system .
docker run -p 5000:5000 -e SECRET_KEY=change-me quiz-system
```

Then open **http://127.0.0.1:5000**. The first time the container starts with an empty
database, it loads the sample data automatically, so the test logins below work.
The data is stored inside the container and is lost when the container is removed.
Stop it with **Ctrl + C**.

**Optional settings:** copy `deployment/.env.example` to the project folder, rename the copy
to `.env` and change `SECRET_KEY`. Without a `.env` file the app uses safe defaults
for local testing.

## Sample data and test logins
`python src/seed.py` **deletes everything in the database** and fills it with sample data:
one course (CSAI 203, join code `CSAI203A`), questions of every type, and quizzes in
every state (open, short timer, upcoming, missed, draft).

The password for every account is **`Password123`**.

| Role | Email |
| --- | --- |
| Admin | admin@zewailcity.edu.eg |
| Instructor | instructor@zewailcity.edu.eg |
| Student | student1@zewailcity.edu.eg |
| Student | student2@zewailcity.edu.eg |

Run it again at any time to get a fresh database.

## Running the tests
```powershell
pytest
```

The suite has 44 tests (unit and `test_client()` integration tests). GitHub Actions
(`.github/workflows/ci.yml`) runs them on every push and pull request, then builds the
Docker image and checks that the container answers.

## Documents
- [Software Requirements Specification](docs/CSAI203_SRS_202400078.pdf)
- [Design Document](docs/CSAI203_Design_202400078.pdf)
- [Phase 4 Traceability Report](docs/CSAI203_Traceability_202400078.pdf)
- [Final Report (Phase 5)](docs/CSAI203_FinalReport_202400078.pdf)
- [Bonus Report](docs/CSAI203_BonusReport_202400078.pdf)
- [Database schema](docs/schema.sql)