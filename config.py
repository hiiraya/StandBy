import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "13de575edce592730a8f76508b6ec96a9bc8e2e85d85b693898aad13b97b8622")

    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///standby.db")

    SQLALCHEMY_TRACK_MODIFICATIONS = False
