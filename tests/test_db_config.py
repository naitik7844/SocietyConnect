import os
import unittest
import tempfile
from unittest.mock import patch
from config import Config, TestConfig, get_database_config
from app import create_app


class TestDatabaseConfiguration(unittest.TestCase):
    """
    Focused test suite verifying environment-based database configuration,
    support for existing DB_* environment variables, local development compatibility,
    and Aiven MySQL TLS/SSL requirements.
    """

    def test_default_local_dev_configuration(self):
        """Local development defaults to localhost without enforcing SSL."""
        env = {
            'DB_HOST': 'localhost',
            'DB_PORT': '3306',
            'DB_USER': 'root',
            'DB_PASSWORD': '',
            'DB_NAME': 'society_management',
        }
        uri, engine_options = get_database_config(env)
        self.assertEqual(uri, 'mysql+pymysql://root:@localhost:3306/society_management')
        self.assertNotIn('connect_args', engine_options)
        self.assertTrue(engine_options.get('pool_pre_ping'))

    def test_custom_db_credentials_from_env(self):
        """Custom DB credentials provided via environment variables are correctly used."""
        env = {
            'DB_HOST': '127.0.0.1',
            'DB_PORT': '3307',
            'DB_USER': 'custom_user',
            'DB_PASSWORD': 'custom_pass_with_@special!',
            'DB_NAME': 'custom_society_db',
        }
        uri, engine_options = get_database_config(env)
        self.assertIn('custom_user', uri)
        self.assertIn('custom_pass_with_%40special%21', uri)  # URL-encoded special character
        self.assertIn('127.0.0.1:3307/custom_society_db', uri)
        self.assertNotIn('connect_args', engine_options)

    def test_remote_host_aiven_enables_tls_ssl(self):
        """Connecting to a remote Aiven host automatically configures TLS/SSL."""
        env = {
            'DB_HOST': 'mysql-12345-myproject.aivencloud.com',
            'DB_PORT': '15234',
            'DB_USER': 'avnadmin',
            'DB_PASSWORD': 'remote_password',
            'DB_NAME': 'defaultdb',
        }
        uri, engine_options = get_database_config(env)
        self.assertIn('mysql-12345-myproject.aivencloud.com:15234/defaultdb', uri)
        self.assertIn('connect_args', engine_options)
        self.assertIn('ssl', engine_options['connect_args'])
        self.assertFalse(engine_options['connect_args']['ssl'].get('check_hostname'))

    def test_aiven_service_uri_with_ssl_mode_required(self):
        """
        Aiven Service URI containing '?ssl-mode=REQUIRED' is converted to 'mysql+pymysql://',
        the 'ssl-mode' query parameter is safely removed to prevent PyMySQL TypeError,
        and TLS is enabled in connect_args.
        """
        aiven_uri = 'mysql://avnadmin:securepass123@mysql-prod.aivencloud.com:21345/defaultdb?ssl-mode=REQUIRED'
        env = {'DATABASE_URL': aiven_uri}
        uri, engine_options = get_database_config(env)

        self.assertTrue(uri.startswith('mysql+pymysql://'))
        self.assertNotIn('ssl-mode', uri)
        self.assertIn('connect_args', engine_options)
        self.assertIn('ssl', engine_options['connect_args'])

    def test_ca_certificate_file_path(self):
        """DB_SSL_CA pointing to a ca.pem file is properly set in connect_args."""
        env = {
            'DB_HOST': 'mysql-prod.aivencloud.com',
            'DB_PORT': '15234',
            'DB_USER': 'avnadmin',
            'DB_PASSWORD': 'secret',
            'DB_NAME': 'defaultdb',
            'DB_SSL_CA': '/var/task/ca.pem',
        }
        uri, engine_options = get_database_config(env)
        self.assertIn('connect_args', engine_options)
        self.assertEqual(engine_options['connect_args']['ssl'].get('ca'), '/var/task/ca.pem')

    def test_ca_certificate_raw_pem_content(self):
        """DB_SSL_CA provided as raw PEM certificate content is written to a temp file and configured."""
        dummy_pem = '-----BEGIN CERTIFICATE-----\nMIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8A\n-----END CERTIFICATE-----'
        env = {
            'DB_HOST': 'mysql-prod.aivencloud.com',
            'DB_PORT': '15234',
            'DB_USER': 'avnadmin',
            'DB_PASSWORD': 'secret',
            'DB_NAME': 'defaultdb',
            'DB_SSL_CA': dummy_pem,
        }
        uri, engine_options = get_database_config(env)
        self.assertIn('connect_args', engine_options)
        ca_path = engine_options['connect_args']['ssl'].get('ca')
        self.assertIsNotNone(ca_path)
        self.assertTrue(os.path.exists(ca_path))
        with open(ca_path, 'r', encoding='utf-8') as f:
            content = f.read()
        self.assertIn('BEGIN CERTIFICATE', content)

    def test_test_config_sqlite_isolated(self):
        """TestConfig retains clean SQLite in-memory setup and empty engine options."""
        self.assertEqual(TestConfig.SQLALCHEMY_DATABASE_URI, 'sqlite:///:memory:')
        self.assertEqual(TestConfig.SQLALCHEMY_ENGINE_OPTIONS, {})
        app = create_app(TestConfig)
        self.assertIsNotNone(app)


if __name__ == '__main__':
    unittest.main()
