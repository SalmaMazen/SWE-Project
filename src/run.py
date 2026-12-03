"""
Start the website. From the SWE-Project folder run:
    python src/run.py
then open http://127.0.0.1:5000 in your browser.
"""
from app import create_app

# Build the app using the factory in src/app/__init__.py
app = create_app()

if __name__ == "__main__":
    # debug=True: the server restarts by itself when you save a file
    # and shows detailed error pages. Never use it in a real deployment.
    app.run(debug=True)