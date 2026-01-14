"""
Unit tests for Claude Config Tool.
Tests the config editor and API endpoints.
"""
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
from app import app, ClaudeConfigManager, GLMClient


@pytest.fixture
def client():
    """Create a test client for the Flask app."""
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client


@pytest.fixture
def temp_config_file():
    """Create a temporary config file for testing."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
        test_config = {"apiUrl": "https://api.anthropic.com", "models": []}
        json.dump(test_config, f)
        temp_path = f.name

    yield temp_path

    # Cleanup
    os.unlink(temp_path)
    if os.path.exists(temp_path + '.backup.json'):
        os.unlink(temp_path + '.backup.json')


class TestClaudeConfigManager:
    """Tests for ClaudeConfigManager class."""

    def test_read_config(self, temp_config_file):
        """Test reading configuration from file."""
        manager = ClaudeConfigManager(Path(temp_config_file))
        config = manager.read_config()

        assert config["apiUrl"] == "https://api.anthropic.com"
        assert "models" in config

    def test_write_config(self, temp_config_file):
        """Test writing configuration to file."""
        manager = ClaudeConfigManager(Path(temp_config_file))

        new_config = {
            "apiUrl": "https://api.example.com",
            "models": ["model1", "model2"]
        }
        manager.write_config(new_config)

        # Read back and verify
        config = manager.read_config()
        assert config["apiUrl"] == "https://api.example.com"
        assert config["models"] == ["model1", "model2"]

    def test_write_invalid_json(self, temp_config_file):
        """Test that writing invalid JSON raises an error."""
        manager = ClaudeConfigManager(Path(temp_config_file))

        with pytest.raises(ValueError):
            manager.write_config({"invalid": json.loads("{"})})


class TestGLMClient:
    """Tests for GLMClient class."""

    def test_init(self):
        """Test GLMClient initialization."""
        client = GLMClient("test-key", "https://api.example.com")
        assert client.api_key == "test-key"
        assert client.api_url == "https://api.example.com"

    @patch('app.requests.post')
    def test_chat_completion_success(self, mock_post):
        """Test successful chat completion."""
        mock_response = Mock()
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "Test response"}}]
        }
        mock_response.raise_for_status = Mock()
        mock_post.return_value = mock_response

        client = GLMClient("test-key", "https://api.example.com")
        result = client.chat_completion([{"role": "user", "content": "Hello"}])

        assert "choices" in result

    @patch('app.requests.post')
    def test_chat_completion_failure(self, mock_post):
        """Test chat completion with API error."""
        mock_post.side_effect = Exception("API Error")

        client = GLMClient("test-key", "https://api.example.com")

        with pytest.raises(Exception):
            client.chat_completion([{"role": "user", "content": "Hello"}])


class TestAPIEndpoints:
    """Tests for API endpoints."""

    def test_health_endpoint(self, client):
        """Test the health check endpoint."""
        response = client.get('/health')
        data = json.loads(response.data)

        assert response.status_code == 200
        assert data["status"] == "healthy"

    def test_index_redirect(self, client):
        """Test that index route returns HTML."""
        response = client.get('/')
        assert response.status_code == 200
        assert b'Claude Config Tool' in response.data

    def test_get_config(self, client, temp_config_file):
        """Test getting configuration via API."""
        with patch('app.config_manager') as mock_manager:
            mock_manager.read_config.return_value = {"test": "config"}
            mock_manager.config_path = Path(temp_config_file)

            response = client.get('/api/config')
            data = json.loads(response.data)

            assert response.status_code == 200
            assert data["success"] is True
            assert data["config"]["test"] == "config"

    def test_update_config_success(self, client, temp_config_file):
        """Test updating configuration via API."""
        new_config = {"apiUrl": "https://new-api.example.com", "models": []}

        with patch('app.config_manager') as mock_manager:
            mock_manager.config_path = Path(temp_config_file)
            mock_manager.write_config = Mock()

            response = client.post(
                '/api/config',
                data=json.dumps(new_config),
                content_type='application/json'
            )
            data = json.loads(response.data)

            assert response.status_code == 200
            assert data["success"] is True
            mock_manager.write_config.assert_called_once()

    def test_update_config_invalid_json(self, client):
        """Test updating configuration with invalid JSON."""
        response = client.post(
            '/api/config',
            data='{"invalid": json}',
            content_type='application/json'
        )
        data = json.loads(response.data)

        assert response.status_code == 400
        assert data["success"] is False
        assert "Invalid JSON" in data["error"]

    def test_update_config_no_data(self, client):
        """Test updating configuration with no data."""
        response = client.post('/api/config', data='', content_type='application/json')
        data = json.loads(response.data)

        assert response.status_code == 400
        assert data["success"] is False

    def test_backup_config(self, client, temp_config_file):
        """Test creating a configuration backup."""
        with patch('app.config_manager') as mock_manager:
            mock_manager.read_config.return_value = {"test": "config"}
            mock_manager.config_path = Path(temp_config_file)

            response = client.post('/api/config/backup')
            data = json.loads(response.data)

            assert response.status_code == 200
            assert data["success"] is True
            assert "backup" in data["message"].lower()

    def test_list_models(self, client):
        """Test listing available models."""
        response = client.get('/api/models')
        data = json.loads(response.data)

        assert response.status_code == 200
        assert data["success"] is True
        assert len(data["models"]) > 0

    def test_validate_config_no_glm_key(self, client):
        """Test validation endpoint without GLM API key."""
        with patch('app.glm_client', None):
            response = client.post(
                '/api/config/validate',
                data=json.dumps({}),
                content_type='application/json'
            )
            data = json.loads(response.data)

            assert response.status_code == 500
            assert data["success"] is False
            assert "GLM API key" in data["error"]


class TestConfigModule:
    """Tests for the config module."""

    def test_get_claude_config_path(self):
        """Test getting expanded config path."""
        from config import Config

        Config.CLAUDE_CONFIG_PATH = "~/test/config.json"
        path = Config.get_claude_config_path()

        assert str(path) == Path("~/test/config.json").expanduser()

    def test_validate_missing_api_key(self):
        """Test validation fails without API key."""
        from config import Config

        Config.GLM_API_KEY = ""
        with pytest.raises(ValueError, match="GLM_API_KEY"):
            Config.validate()

    def test_development_config(self):
        """Test development configuration."""
        from config import DevelopmentConfig

        assert DevelopmentConfig.DEBUG is True

    def test_production_config_validation(self):
        """Test production config validation."""
        from config import ProductionConfig

        ProductionConfig.SECRET_KEY = "prod-key"
        ProductionConfig.GLM_API_KEY = "test-key"
        ProductionConfig.CSRF_SECRET_KEY = "csrf-key"

        assert ProductionConfig.validate() is True

    def test_production_config_fails_with_defaults(self):
        """Test production config fails with default values."""
        from config import ProductionConfig

        ProductionConfig.SECRET_KEY = "dev-secret-key-change-in-production"
        ProductionConfig.GLM_API_KEY = "test-key"

        with pytest.raises(ValueError):
            ProductionConfig.validate()


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
