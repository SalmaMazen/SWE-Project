# The Docker image for the Online Quiz & Auto-Grading System.
# Build it from the project folder:
#     docker build -t quiz-system .
# Run it:
#     docker run -p 5000:5000 -e SECRET_KEY=change-me quiz-system
# then open http://127.0.0.1:5000

FROM python:3.12-slim

# Do not write .pyc files inside the image, and show prints immediately
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install the packages first, so this layer is reused when only the code changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the rest of the project (src, tests, docs, deployment ...)
COPY . .

# The SQLite file lives in instance/, so the folder has to exist
RUN mkdir -p instance

# The app listens on this port (see src/wsgi.py)
EXPOSE 5000

# wsgi.py starts the app on 0.0.0.0 so it is reachable from outside the container
CMD ["python", "src/wsgi.py"]
