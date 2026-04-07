"""Test configuration and fixtures."""
import os

# Set dummy environment variables before importing the app to avoid
# validation errors from external API clients that require keys.
os.environ.setdefault("GOOGLE_API_KEY", "test_key")
os.environ.setdefault("TAVILY_API_KEY", "test_key")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
