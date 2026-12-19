from app import create_app
from app.extensions import db
from app.models.users import Admin
from seed import seed

app = create_app("production")

with app.app_context():
    if Admin.query.first() is None:
        seed()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
