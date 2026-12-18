"""
Entry point used by the Docker image.

run.py starts the app with debug=True, which is fine on a laptop but wrong
inside a container: the debugger must never be open and the auto-reloader
starts a second process. This file starts the same app on 0.0.0.0 so the
port can be published, and with the debugger off.

    python src/wsgi.py
"""
from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
