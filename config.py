"""
SocietyConnect Root Configuration Shim.
Provides backward compatibility for modules and tests importing `config` directly.
"""
from config.settings import Config, TestConfig, get_database_config

__all__ = ['Config', 'TestConfig', 'get_database_config']
