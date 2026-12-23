"""
SocietyConnect Primary Application Runner.
Starts the local development Flask server.
"""
import os
import sys

# Ensure root and app package are in sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app import create_app
from config import Config

app = create_app(Config)

if __name__ == '__main__':
    # Initialize DB tables if they don't exist (useful fallback, though scripts/init_db.py handles detailed seeding)
    with app.app_context():
        from models.db import db
        try:
            db.create_all()
        except Exception as e:
            print(f"Skipping auto db.create_all() since DB connection may need setup: {e}")

    debug_enabled = os.environ.get('FLASK_DEBUG', '0').lower() in ('1', 'true', 'yes')
    app.run(
        host=os.environ.get('HOST', '127.0.0.1'),
        port=int(os.environ.get('PORT', '5000')),
        debug=debug_enabled,
    )

