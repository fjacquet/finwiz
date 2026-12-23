"""Application start-up.

Loads `.env` here because this runs before the imports of `app_initializer`, and some
modules read the environment when imported (timeouts, concurrency, endpoints).
"""

from dotenv import load_dotenv

load_dotenv()
