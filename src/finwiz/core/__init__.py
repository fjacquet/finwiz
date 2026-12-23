"""Application start-up.

Loads `.env` here because this runs before the imports of `app_initializer`, and some
modules read the environment when imported (timeouts, concurrency, endpoints).
"""

import socket

from dotenv import load_dotenv

load_dotenv()

# gnews, feedparser and fredapi set no time limit: a connection lost while the machine
# slept blocked a holding until its 900 s limit. `requests` ignores this default.
socket.setdefaulttimeout(15)
