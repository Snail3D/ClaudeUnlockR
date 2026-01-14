"""
Configuration module for Claude Config Tool.
Loads all configuration from environment variables - never hardcode sensitive data.
"""
import os
from pathlib import Path
from typing import List


class Config:
    """Application configuration loaded from environment variables."""

    # Flask Configuration
    FLASK_APP: str = os.getenv('FLASK_APP', 'app.py')
    FLASK_ENV: str = os.getenv('FLASK_ENV', 'development')
    FLASK_DEBUG: bool = os.getenv('FLASK_DEBUG', 'True').lower() == 'true'
    SECRET_KEY: str = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')

    # Server Configuration
    HOST: str = os.getenv('HOST', '0.0.0.0')
    PORT: int = int(os.getenv('PORT', '5000'))

    # GLM 4.7 API Configuration
    GLM_API_KEY: str = os.getenv('GLM_API_KEY', '')
    GLM_API_URL: str = os.getenv(
        'GLM_API_URL',
        'https://open.bigmodel.cn/api/paas/v4/chat/completions'
    )

    # Claude Config File Path
    CLAUDE_CONFIG_PATH: str = os.getenv(
        'CLAUDE_CONFIG_PATH',
        '~/.config/claude-code/config.json'
    )

    # Security
    ALLOWED_HOSTS: List[str] = os.getenv(
        'ALLOWED_HOSTS',
        'localhost,127.0.0.1'
    ).split(',')
    CSRF_SECRET_KEY: str = os.getenv('CSRF_SECRET_KEY', SECRET_KEY)

    # Database (optional)
    DATABASE_URL: str = os.getenv('DATABASE_URL', 'sqlite:///claude_config.db')

    @classmethod
    def get_claude_config_path(cls) -> Path:
        """Get the expanded path to the Claude config file."""
        return Path(cls.CLAUDE_CONFIG_PATH).expanduser()

    @classmethod
    def validate(cls) -> bool:
        """Validate that required configuration is present."""
        errors = []

        if not cls.GLM_API_KEY:
            errors.append('GLM_API_KEY is required')

        if errors:
            raise ValueError(f'Configuration errors: {", ".join(errors)}')

        return True


# Configuration instances for different environments
class DevelopmentConfig(Config):
    """Development environment configuration."""
    DEBUG: bool = True


class ProductionConfig(Config):
    """Production environment configuration."""
    DEBUG: bool = False
    # Require all sensitive values in production
    @classmethod
    def validate(cls) -> bool:
        errors = []

        if not cls.SECRET_KEY or cls.SECRET_KEY == 'dev-secret-key-change-in-production':
            errors.append('SECRET_KEY must be set in production')
        if not cls.GLM_API_KEY:
            errors.append('GLM_API_KEY is required')
        if not cls.CSRF_SECRET_KEY or cls.CSRF_SECRET_KEY == cls.SECRET_KEY:
            errors.append('CSRF_SECRET_KEY must be different from SECRET_KEY in production')

        if errors:
            raise ValueError(f'Production configuration errors: {", ".join(errors)}')

        return True


class TestingConfig(Config):
    """Testing environment configuration."""
    TESTING: bool = True
    DATABASE_URL: str = 'sqlite:///:memory:'


def get_config() -> type[Config]:
    """Get the appropriate configuration class based on FLASK_ENV."""
    env = os.getenv('FLASK_ENV', 'development')

    config_map = {
        'development': DevelopmentConfig,
        'production': ProductionConfig,
        'testing': TestingConfig,
    }

    return config_map.get(env, DevelopmentConfig)
