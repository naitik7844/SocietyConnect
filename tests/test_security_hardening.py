import re
import unittest

from app import create_app
from config import TestConfig
from app.utils.validators import is_safe_redirect_target, safe_redirect_target
from app.services.billing_service import is_allowed_upload


class CsrfEnabledConfig(TestConfig):
    WTF_CSRF_ENABLED = True


class TestSecurityHardening(unittest.TestCase):
    def test_csrf_rejects_post_without_token(self):
        app = create_app(CsrfEnabledConfig)
        client = app.test_client()
        response = client.post(
            '/auth/login',
            data={'username': 'someone', 'password': 'secret'},
        )
        self.assertEqual(response.status_code, 400)

    def test_csrf_accepts_post_with_token(self):
        app = create_app(CsrfEnabledConfig)
        with app.app_context():
            from app.models import db
            db.create_all()
        client = app.test_client()
        page = client.get('/auth/login')
        self.assertEqual(page.status_code, 200)
        match = re.search(
            r'name="csrf_token"[^>]*value="([^"]+)"', page.data.decode('utf-8')
        )
        self.assertIsNotNone(match, "Login form must include a csrf_token field")
        response = client.post(
            '/auth/login',
            data={
                'username': 'someone',
                'password': 'secret',
                'csrf_token': match.group(1),
            },
        )
        self.assertNotEqual(response.status_code, 400)

    def test_upload_extension_allowlist(self):
        self.assertTrue(is_allowed_upload('receipt.PDF'))
        self.assertTrue(is_allowed_upload('proof.jpg'))
        self.assertTrue(is_allowed_upload('photo.webp'))
        self.assertFalse(is_allowed_upload('payload.svg'))
        self.assertFalse(is_allowed_upload('page.html'))
        self.assertFalse(is_allowed_upload('script.js'))
        self.assertFalse(is_allowed_upload('noextension'))
        self.assertFalse(is_allowed_upload(''))

    def test_safe_redirect_target(self):
        host = 'http://localhost/'
        self.assertTrue(is_safe_redirect_target('/billing/my-bills', host))
        self.assertFalse(is_safe_redirect_target('//evil.example/phish', host))
        self.assertFalse(is_safe_redirect_target('https://evil.example/phish', host))
        self.assertFalse(is_safe_redirect_target('javascript:alert(1)', host))
        self.assertEqual(
            safe_redirect_target('https://evil.example', '/fallback', host), '/fallback'
        )
        self.assertEqual(safe_redirect_target('/ok', '/fallback', host), '/ok')

    def test_login_rate_limit_blocks_after_repeated_failures(self):
        from app.models import db, User, Role

        app = create_app(TestConfig)
        with app.app_context():
            db.create_all()
            role = Role(name='Resident', description='Resident')
            db.session.add(role)
            db.session.commit()
            user = User(
                username='ratelimit_target',
                email='ratelimit@test.com',
                role_id=role.id,
                status='Active',
            )
            user.set_password('CorrectPass123!')
            db.session.add(user)
            db.session.commit()

        client = app.test_client()
        for _ in range(5):
            res = client.post(
                '/auth/login',
                data={'username': 'ratelimit_target', 'password': 'wrong'},
            )
            self.assertEqual(res.status_code, 200)

        blocked = client.post(
            '/auth/login',
            data={'username': 'ratelimit_target', 'password': 'CorrectPass123!'},
        )
        self.assertEqual(blocked.status_code, 429)


if __name__ == '__main__':
    unittest.main()
