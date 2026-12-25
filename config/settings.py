import os
import tempfile
from urllib.parse import quote_plus
from dotenv import load_dotenv

# Base project root directory
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

# Load environment variables from .env file at project root
load_dotenv(os.path.join(BASE_DIR, '.env'))


def get_database_config(env=None):
    """
    Build SQLAlchemy database URI and engine options from environment variables.
    Supports individual DB_* variables and full DATABASE_URL (e.g. Aiven Service URI).
    Configures TLS/SSL according to Aiven / PyMySQL specifications when connecting
    to remote databases without leaking credentials.
    """
    if env is None:
        env = os.environ

    db_user = env.get('DB_USER', 'root')
    db_password = env.get('DB_PASSWORD', '')
    db_host = env.get('DB_HOST', 'localhost')
    db_port = env.get('DB_PORT', '3306')
    db_name = env.get('DB_NAME', 'society_management')

    raw_url = env.get('DATABASE_URL') or env.get('SQLALCHEMY_DATABASE_URI')
    ssl_ca = (
        env.get('DB_SSL_CA')
        or env.get('MYSQL_ATTR_SSL_CA')
        or env.get('AIVEN_CA_CERT')
        or env.get('DB_SSL_CERT')
    )
    ssl_mode = env.get('DB_SSL_MODE', '').upper()
    ssl_flag = env.get('DB_SSL', '').lower() in ('true', '1', 'yes', 'required')

    ssl_args = {}
    url_ssl_mode = None
    url_ssl_ca = None

    if raw_url:
        if raw_url.startswith('mysql://'):
            raw_url = raw_url.replace('mysql://', 'mysql+pymysql://', 1)

        # Parse URL to cleanly extract query params and remove PyMySQL-incompatible flags like ssl-mode
        import urllib.parse
        parts = urllib.parse.urlsplit(raw_url)
        query_params = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
        filtered_query = []
        for k, v in query_params:
            k_lower = k.lower()
            if k_lower in ('ssl-mode', 'ssl_mode'):
                url_ssl_mode = v.upper()
            elif k_lower in ('ssl_ca', 'ssl-ca'):
                url_ssl_ca = v
            else:
                filtered_query.append((k, v))

        new_query = urllib.parse.urlencode(filtered_query)
        db_uri = urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, new_query, parts.fragment))
        host_to_check = parts.hostname or ''
    else:
        db_uri = f"mysql+pymysql://{quote_plus(db_user)}:{quote_plus(db_password)}@{db_host}:{db_port}/{db_name}"
        host_to_check = db_host

    is_remote = host_to_check.lower() not in ('localhost', '127.0.0.1', '')
    effective_ca = ssl_ca or url_ssl_ca
    effective_ssl_mode = ssl_mode or url_ssl_mode
    ssl_disabled = effective_ssl_mode == 'DISABLED' or env.get('DB_SSL', '').lower() in ('false', '0', 'no')

    if not ssl_disabled:
        if effective_ca:
            # Handle CA certificate provided either as file path or raw PEM content
            if '-----BEGIN CERTIFICATE-----' in effective_ca:
                ca_path = os.path.join(tempfile.gettempdir(), 'aiven_ca.pem')
                try:
                    with open(ca_path, 'w', encoding='utf-8') as f:
                        f.write(effective_ca)
                    ssl_args['ca'] = ca_path
                except OSError:
                    pass
            else:
                ssl_args['ca'] = effective_ca
        elif is_remote or ssl_flag or effective_ssl_mode in ('REQUIRED', 'VERIFY_CA', 'VERIFY_IDENTITY', 'PREFERRED'):
            # PyMySQL requires a dict (e.g. {'check_hostname': False}) to initialize TLS context
            # without requiring a local certificate file, satisfying Aiven's require_secure_transport
            ssl_args['check_hostname'] = False

    engine_options = {
        'pool_pre_ping': True,
        'pool_recycle': 280,
    }
    if ssl_args:
        engine_options['connect_args'] = {'ssl': ssl_args}

    return db_uri, engine_options


def _resolve_secret_key(env=None):
    """
    Resolve the Flask SECRET_KEY. A weak development fallback is only allowed
    in explicit local development; every other environment must configure a
    real key or fail fast at startup rather than run with forgeable sessions.
    """
    if env is None:
        env = os.environ
    key = (env.get('SECRET_KEY') or '').strip()
    if key:
        return key
    is_dev = (
        (env.get('FLASK_ENV') or '').lower() == 'development'
        or (env.get('FLASK_DEBUG') or '').lower() in ('1', 'true', 'yes')
    )
    if is_dev:
        return 'dev_only_insecure_secret_key_change_me'
    # Unconfigured outside development: create_app() refuses to start (fail fast),
    # but import stays safe for tooling/tests that supply their own config.
    return None


class Config:
    # Flask application configuration
    SECRET_KEY = _resolve_secret_key()
    DEBUG = os.environ.get('FLASK_ENV') == 'development'

    # Database configuration defaults / fallbacks
    DB_USER = os.environ.get('DB_USER', 'root')
    DB_PASSWORD = os.environ.get('DB_PASSWORD', '')
    DB_HOST = os.environ.get('DB_HOST', 'localhost')
    DB_PORT = os.environ.get('DB_PORT', '3306')
    DB_NAME = os.environ.get('DB_NAME', 'society_management')

    # Resolve database URI and engine options
    SQLALCHEMY_DATABASE_URI, SQLALCHEMY_ENGINE_OPTIONS = get_database_config()
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Complaint workflow configuration
    COMPLAINT_OVERDUE_HOURS = int(os.environ.get('COMPLAINT_OVERDUE_HOURS', 24))

    # Uploads configuration
    # Serverless platforms (Vercel, AWS Lambda) have read-only filesystems outside /tmp.
    IS_SERVERLESS = bool(
        os.environ.get('VERCEL')
        or os.environ.get('AWS_LAMBDA_FUNCTION_NAME')
        or os.environ.get('SERVERLESS')
    )

    if os.environ.get('UPLOAD_FOLDER'):
        UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER')
    elif IS_SERVERLESS:
        UPLOAD_FOLDER = os.path.join(tempfile.gettempdir(), 'society_connect_uploads')
    else:
        # Default to app/static/uploads or static/uploads
        app_uploads = os.path.join(BASE_DIR, 'app', 'static', 'uploads')
        legacy_uploads = os.path.join(BASE_DIR, 'static', 'uploads')
        UPLOAD_FOLDER = app_uploads if os.path.exists(os.path.join(BASE_DIR, 'app')) else legacy_uploads

    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB limit

    # Cloud upload storage (Supabase Storage). When unset, uploads use UPLOAD_FOLDER.
    SUPABASE_URL = (os.environ.get('SUPABASE_URL') or '').strip()
    SUPABASE_SERVICE_ROLE_KEY = (os.environ.get('SUPABASE_SERVICE_ROLE_KEY') or '').strip()
    SUPABASE_STORAGE_BUCKET = (os.environ.get('SUPABASE_STORAGE_BUCKET') or 'societyconnect').strip() or 'societyconnect'

    # Razorpay Payment Gateway configuration
    RAZORPAY_KEY_ID = os.environ.get('RAZORPAY_KEY_ID', '')
    RAZORPAY_KEY_SECRET = os.environ.get('RAZORPAY_KEY_SECRET', '')
    RAZORPAY_WEBHOOK_SECRET = os.environ.get('RAZORPAY_WEBHOOK_SECRET', '')

    # Optional integrations (safe no-ops when keys are absent)
    RESEND_API_KEY = (os.environ.get('RESEND_API_KEY') or '').strip()
    BREVO_API_KEY = (os.environ.get('BREVO_API_KEY') or '').strip()
    EMAIL_FROM = (os.environ.get('EMAIL_FROM') or 'SocietyConnect <onboarding@resend.dev>').strip()
    SENTRY_DSN = (os.environ.get('SENTRY_DSN') or '').strip()

    # Demo mode powers the one-click demo login helper and password-reset fallback.
    # Disable explicitly with DEMO_MODE=false on a real deployment.
    DEMO_MODE = (os.environ.get('DEMO_MODE') or ('true' if IS_SERVERLESS else 'false')).lower() in ('1', 'true', 'yes', 'on')
    # Optional: set DEMO_ADMIN_PASSWORD to also show a one-click Admin tile on the demo login.
    DEMO_ADMIN_PASSWORD = (os.environ.get('DEMO_ADMIN_PASSWORD') or '').strip()

    # Cache-busting token appended to static asset URLs (change on releases).
    ASSET_VERSION = os.environ.get('ASSET_VERSION', '20261225a')


class TestConfig(Config):
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    SQLALCHEMY_ENGINE_OPTIONS = {}
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SECRET_KEY = 'test_secret_key_society_connect'
    WTF_CSRF_ENABLED = False
    COMPLAINT_OVERDUE_HOURS = 24
    UPLOAD_FOLDER = os.path.join(tempfile.gettempdir(), 'society_connect_test_uploads')
    RAZORPAY_KEY_ID = 'rzp_test_society_connect_key'
    RAZORPAY_KEY_SECRET = 'rzp_test_secret_society_connect'
    RAZORPAY_WEBHOOK_SECRET = 'rzp_test_webhook_secret'
    SUPABASE_URL = ''
    SUPABASE_SERVICE_ROLE_KEY = ''
    SUPABASE_STORAGE_BUCKET = 'societyconnect'
    DEMO_MODE = False
    DEMO_ADMIN_PASSWORD = ''
    RESEND_API_KEY = ''
    BREVO_API_KEY = ''
    SENTRY_DSN = ''

