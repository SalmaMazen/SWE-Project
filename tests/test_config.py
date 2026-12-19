import pytest
from app import create_app
from config import DevelopmentConfig, TestingConfig


def test_testing_config_uses_an_isolated_in_memory_database():
    app = create_app("testing")
    assert app.config["TESTING"] is True
    assert app.config["SQLALCHEMY_DATABASE_URI"] == "sqlite:///:memory:"


def test_development_config_turns_debug_on():
    app = create_app("development")
    assert app.config["DEBUG"] is True
    assert app.config["TESTING"] is False


def test_production_refuses_the_default_secret_key():
    with pytest.raises(RuntimeError):
        create_app("production")


def test_unknown_config_name_is_rejected():
    with pytest.raises(ValueError):
        create_app("staging")


def test_each_call_builds_a_separate_app():
    first = create_app("testing")
    second = create_app("testing")
    assert first is not second


def test_a_config_class_can_still_be_passed():
    app = create_app(TestingConfig)
    assert app.config["TESTING"] is True
    assert DevelopmentConfig.DEBUG is True