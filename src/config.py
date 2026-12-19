import os
from dotenv import load_dotenv

load_dotenv()

DEV_SECRET_KEY = "dev-secret-change-me"

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", DEV_SECRET_KEY)
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///quiz.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    REMEMBER_COOKIE_DURATION = 60 * 60 * 24 * 14  
    DEBUG = False
    TESTING = False 

    @staticmethod
    def init_app(app):
        pass
        
class DevelopmentConfig(Config):
    DEBUG = True

class TestingConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"

class ProductionConfig(Config):
    @staticmethod
    def init_app(app):
        if app.config["SECRET_KEY"] == DEV_SECRET_KEY:
            raise RuntimeError(
                "Production needs its own SECRET_KEY: set the SECRET_KEY environment variable.")


config_by_name = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}

TestConfig = TestingConfig