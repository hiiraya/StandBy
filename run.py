import os
import time

os.environ.setdefault("TZ", "Asia/Manila")
try:
    time.tzset()
except AttributeError:
    pass

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
