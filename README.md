# Online Quiz & Auto-Grading System

CSAI 203 – Introduction to Software Engineering, Fall 2026, Zewail City

## Team members
- Nancy Yasser Zakaria – question bank and quiz authoring
- Noureen Nabil Ibrahim – accounts and courses
- Salma Mazen AbdelRasheed – dashboard, quiz taking, grading and analytics

## Project description
A web application that replaces paper quizzes and manual grading. Instructors build
question banks (MCQ, multi-select, true/false, matching), create timed quizzes for their
courses and view statistics. Students join courses with a join code, take timed quizzes
with autosave, and see their results right after submitting. Built with Python Flask,
SQLite (SQLAlchemy) and HTML/CSS/JavaScript, following the MVC pattern.

## Repository structure
| Folder | Contents |
| --- | --- |
| `docs/` | SRS, design document, reports and testing evidence |
| `src/` | all source code: `src/app/models` (Model), `src/app/templates` (View), `src/app/controllers` (Controller) |
| `tests/` | unit tests |
| `deployment/` | deployment instructions and configuration files |

## Setup and running
Run these from the repository folder (Windows PowerShell):

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python src/run.py
```

Then open http://127.0.0.1:5000 in your browser.

Run the tests with:

```powershell
pytest
```

## Documents
- [Software Requirements Specification](docs/CSAI203_SRS_202400078.pdf)
- [Design Document](docs/CSAI203_Design_202400078.pdf)