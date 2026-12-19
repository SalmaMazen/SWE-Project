from flask import Flask, render_template, redirect, url_for
from flask_login import current_user
from config import Config
from app.extensions import db, login_manager


def create_app(config_class=Config):
    app = Flask(__name__, instance_relative_config=True)

    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)

    from app.controllers.auth import auth_bp
    from app.controllers.admin import admin_bp
    from app.controllers.courses import courses_bp
    from app.controllers.questions import questions_bp
    from app.controllers.quizzes import quizzes_bp
    from app.controllers.dashboard import dashboard_bp
    from app.controllers.attempts import attempts_bp
    from app.controllers.results import results_bp
    from app.controllers.stats import stats_bp

    for bp in (auth_bp, admin_bp, courses_bp,                     
               questions_bp, quizzes_bp,                          
               dashboard_bp, attempts_bp, results_bp, stats_bp): 
        app.register_blueprint(bp)

    @app.route("/")
    def index():
        if current_user.is_authenticated:
            if current_user.role == "student":
                return redirect(url_for("dashboard.show_dashboard"))
            if current_user.role == "instructor":
                return redirect(url_for("courses.my_courses"))
            if current_user.role == "admin":
                return redirect(url_for("admin.list_courses"))
        return render_template("index.html")
    

    with app.app_context():
        from app import models  
        db.create_all()

    return app