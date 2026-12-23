import io
import os
import unittest
from unittest.mock import patch

from app import create_app
from config import TestConfig
from app.utils.storage import StorageError, is_cloud_storage_configured, load_upload, save_upload


class FakeUpload:
    def __init__(self, data, filename='proof.pdf', content_type='application/pdf'):
        self._data = data
        self.filename = filename
        self.content_type = content_type

    def read(self):
        return self._data


class TestUploadStorage(unittest.TestCase):
    def _make_app(self, **overrides):
        class Cfg(TestConfig):
            pass
        for key, value in overrides.items():
            setattr(Cfg, key, value)
        app = create_app(Cfg)
        return app

    def test_local_save_and_load_roundtrip(self):
        app = self._make_app()
        with app.app_context():
            self.assertFalse(is_cloud_storage_configured())
            size = save_upload(FakeUpload(b'hello proof'), 'payment_proofs/test_file.pdf')
            self.assertEqual(size, 11)
            loaded = load_upload('payment_proofs/test_file.pdf')
            self.assertIsNotNone(loaded)
            data, content_type = loaded
            self.assertEqual(data, b'hello proof')
            self.assertEqual(content_type, 'application/pdf')
            # Cleanup
            path = os.path.join(app.config['UPLOAD_FOLDER'], 'payment_proofs', 'test_file.pdf')
            if os.path.exists(path):
                os.remove(path)

    def test_load_missing_returns_none(self):
        app = self._make_app()
        with app.app_context():
            self.assertIsNone(load_upload('payment_proofs/does_not_exist.pdf'))

    def test_traversal_paths_rejected(self):
        app = self._make_app()
        with app.app_context():
            with self.assertRaises(StorageError):
                save_upload(FakeUpload(b'x'), '../escape.pdf')
            self.assertIsNone(load_upload('../../etc/passwd'))

    def test_cloud_storage_used_when_configured(self):
        app = self._make_app(
            SUPABASE_URL='https://example.supabase.co',
            SUPABASE_SERVICE_ROLE_KEY='service-role-key',
            SUPABASE_STORAGE_BUCKET='societyconnect',
        )

        class Resp:
            def __init__(self, status_code, content=b'', headers=None, text=''):
                self.status_code = status_code
                self.content = content
                self.headers = headers or {}
                self.text = text

        with app.app_context():
            self.assertTrue(is_cloud_storage_configured())
            with patch('app.utils.storage.requests.post', return_value=Resp(200)) as post, \
                 patch('app.utils.storage.requests.get', return_value=Resp(200, content=b'cloud-bytes', headers={'Content-Type': 'application/pdf'})) as get:
                size = save_upload(FakeUpload(b'cloud-bytes'), 'billing/doc.pdf')
                self.assertEqual(size, 11)
                post.assert_called_once()
                args, kwargs = post.call_args
                self.assertTrue(args[0].endswith('/storage/v1/object/societyconnect/billing/doc.pdf'))
                self.assertEqual(kwargs['headers']['Authorization'], 'Bearer service-role-key')
                self.assertEqual(kwargs['headers']['apikey'], 'service-role-key')

                loaded = load_upload('billing/doc.pdf')
                self.assertEqual(loaded, (b'cloud-bytes', 'application/pdf'))
                get.assert_called_once()

    def test_cloud_upload_failure_raises(self):
        app = self._make_app(
            SUPABASE_URL='https://example.supabase.co',
            SUPABASE_SERVICE_ROLE_KEY='service-role-key',
        )

        class Resp:
            status_code = 403
            text = 'forbidden'

        with app.app_context():
            with patch('app.utils.storage.requests.post', return_value=Resp()):
                with self.assertRaises(StorageError):
                    save_upload(FakeUpload(b'x'), 'billing/doc.pdf')


if __name__ == '__main__':
    unittest.main()
