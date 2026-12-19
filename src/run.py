"""
Start the website. From the SWE-Project folder run:
    python src/run.py
then open http://127.0.0.1:5000 in your browser.
"""
from app import create_app

app = create_app("development")

if __name__ == "__main__":
    app.run(debug=app.config["DEBUG"])