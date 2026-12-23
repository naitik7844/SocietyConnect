"""
Upload storage abstraction for SocietyConnect.

Uses Supabase Storage (S3-style REST API) when SUPABASE_URL and
SUPABASE_SERVICE_ROLE_KEY are configured, which keeps uploads durable on
serverless hosts such as Vercel (where only /tmp is writable and ephemeral).
Falls back to the local UPLOAD_FOLDER (app/static/uploads or /tmp) when
Supabase is not configured, so local development and tests work unchanged.
"""
import logging
import mimetypes
import os

import requests
from flask import current_app

logger = logging.getLogger(__name__)

SUPABASE_TIMEOUT_SECONDS = 30


class StorageError(Exception):
    """Raised when an upload cannot be persisted to the configured backend."""


def _config_value(name, default=''):
    value = None
    try:
        value = current_app.config.get(name)
    except RuntimeError:
        # Outside an application context: fall back to environment variables.
        value = None
    if value is None:
        value = os.environ.get(name, default)
    return (value or '').strip()


def is_cloud_storage_configured():
    """True when Supabase Storage credentials are present."""
    return bool(_config_value('SUPABASE_URL') and _config_value('SUPABASE_SERVICE_ROLE_KEY'))


def _bucket_name():
    return _config_value('SUPABASE_STORAGE_BUCKET') or 'societyconnect'


def _safe_rel_path(rel_path):
    rel_path = (rel_path or '').replace('\\', '/').lstrip('/')
    if not rel_path or '..' in rel_path.split('/'):
        return None
    return rel_path


def _supabase_object_url(rel_path):
    base = _config_value('SUPABASE_URL').rstrip('/')
    return f"{base}/storage/v1/object/{_bucket_name()}/{rel_path}"


def _supabase_headers(extra=None):
    key = _config_value('SUPABASE_SERVICE_ROLE_KEY')
    headers = {
        'Authorization': f'Bearer {key}',
        'apikey': key,
    }
    if extra:
        headers.update(extra)
    return headers


def save_upload(file_storage, rel_path):
    """
    Persist an uploaded Werkzeug FileStorage under `rel_path` and return the
    stored size in bytes. Raises StorageError if the backend rejects the write.
    """
    safe_path = _safe_rel_path(rel_path)
    if not safe_path:
        raise StorageError("Invalid upload path")

    data = file_storage.read()

    if is_cloud_storage_configured():
        content_type = getattr(file_storage, 'content_type', None) or 'application/octet-stream'
        try:
            response = requests.post(
                _supabase_object_url(safe_path),
                data=data,
                headers=_supabase_headers({
                    'Content-Type': content_type,
                    'x-upsert': 'false',
                }),
                timeout=SUPABASE_TIMEOUT_SECONDS,
            )
        except requests.RequestException as exc:
            logger.exception("Supabase upload failed for %s", safe_path)
            raise StorageError("Cloud upload failed") from exc

        if response.status_code not in (200, 201):
            logger.error(
                "Supabase upload rejected for %s (status %s): %s",
                safe_path, response.status_code, (response.text or '')[:300],
            )
            raise StorageError("Cloud upload failed")
        return len(data)

    folder = current_app.config.get('UPLOAD_FOLDER', 'app/static/uploads')
    save_path = os.path.join(folder, safe_path)
    os.makedirs(os.path.dirname(save_path), exist_ok=True)
    with open(save_path, 'wb') as handle:
        handle.write(data)
    return len(data)


def load_upload(rel_path):
    """
    Return (bytes, content_type) for a previously stored upload, or None when
    the file does not exist in the active backend.
    """
    safe_path = _safe_rel_path(rel_path)
    if not safe_path:
        return None

    if is_cloud_storage_configured():
        try:
            response = requests.get(
                _supabase_object_url(safe_path),
                headers=_supabase_headers(),
                timeout=SUPABASE_TIMEOUT_SECONDS,
            )
        except requests.RequestException:
            logger.exception("Supabase download failed for %s", safe_path)
            return None
        if response.status_code != 200:
            return None
        content_type = (
            response.headers.get('Content-Type')
            or mimetypes.guess_type(safe_path)[0]
            or 'application/octet-stream'
        )
        return response.content, content_type

    candidates = []
    folder = current_app.config.get('UPLOAD_FOLDER')
    if folder:
        candidates.append(os.path.join(folder, safe_path))
    candidates.append(os.path.join(current_app.root_path, 'static', 'uploads', safe_path))
    for path in candidates:
        if os.path.exists(path):
            with open(path, 'rb') as handle:
                data = handle.read()
            content_type = mimetypes.guess_type(safe_path)[0] or 'application/octet-stream'
            return data, content_type
    return None
