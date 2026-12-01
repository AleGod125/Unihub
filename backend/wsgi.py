"""WSGI entry point: `flask --app wsgi run` in development, gunicorn in production."""
from dotenv import load_dotenv

load_dotenv()

from app import create_app  # noqa: E402

app = create_app()
