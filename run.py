import os
import time

# The ministry runs on Philippine time. Pinning the process timezone keeps any
# stray datetime.now()/date.today() in line with the PHT helpers in app/utils.py.
os.environ.setdefault("TZ", "Asia/Manila")
try:
    time.tzset()
except AttributeError:  # not available on Windows
    pass

from app import create_app  # noqa: E402

app = create_app()

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000, debug=True)
