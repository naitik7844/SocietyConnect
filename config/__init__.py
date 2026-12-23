"""
Configuration Package for SocietyConnect.
Exports application configuration classes and database resolver functions.
"""
from config.settings import Config, TestConfig, get_database_config

__all__ = ['Config', 'TestConfig', 'get_database_config']

