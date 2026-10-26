import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "13de575edce592730a8f76508b6ec96a9bc8e2e85d85b693898aad13b97b8622")

    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///standby.db")

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Checklist photo uploads (PNG/JPG). Kept in the instance folder, served
    # through a login-protected route rather than straight from /static.
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024
    MAX_UPLOAD_BYTES = 5 * 1024 * 1024
