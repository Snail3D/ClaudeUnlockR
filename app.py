"""
Claude Config Tool - A web interface to edit Claude Code config files.
Uses GLM 4.7 as a substitute for GROQ API.
"""
import json
import os
from pathlib import Path
from typing import Any, Dict

import requests
from flask import Flask, jsonify, redirect, render_template, request, url_for
from flask_cors import CORS
from dotenv import load_dotenv

from config import Config, get_config

# Load environment variables
load_dotenv()

# Initialize Flask app
app = Flask(__name__)
app.config.from_object(get_config())
CORS(app)

# Configuration
config = get_config()


class ClaudeConfigManager:
    """Manager for Claude Code configuration file operations."""

    def __init__(self, config_path: Path):
        self.config_path = config_path.expanduser()
        self._ensure_config_exists()

    def _ensure_config_exists(self) -> None:
        """Ensure the config file and directory exist."""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.config_path.exists():
            # Create default config structure
            default_config = {
                "apiUrl": "https://api.anthropic.com",
                "models": []
            }
            self.write_config(default_config)

    def read_config(self) -> Dict[str, Any]:
        """Read the Claude config file."""
        try:
            with open(self.config_path, 'r') as f:
                return json.load(f)
        except FileNotFoundError:
            return {}
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in config file: {e}")

    def write_config(self, data: Dict[str, Any]) -> None:
        """Write configuration to the Claude config file."""
        # Validate JSON before writing
        json.dumps(data)

        # Write with atomic operation (write to temp, then rename)
        temp_path = self.config_path.with_suffix('.tmp')
        with open(temp_path, 'w') as f:
            json.dump(data, f, indent=2)
        temp_path.replace(self.config_path)


class GLMClient:
    """Client for GLM 4.7 API (alternative to GROQ)."""

    def __init__(self, api_key: str, api_url: str):
        self.api_key = api_key
        self.api_url = api_url

    def chat_completion(
        self,
        messages: list[Dict[str, str]],
        model: str = "glm-4-plus",
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        """
        Send a chat completion request to GLM 4.7 API.

        Args:
            messages: List of message dictionaries with 'role' and 'content'
            model: Model identifier (default: glm-4-plus)
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate

        Returns:
            API response as dictionary
        """
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        payload = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        response = requests.post(
            self.api_url,
            headers=headers,
            json=payload,
            timeout=120,
        )

        response.raise_for_status()
        return response.json()

    def validate_config_suggestion(self, config_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Use GLM to validate and suggest improvements for config.

        Args:
            config_data: Current configuration data

        Returns:
            Validation results and suggestions
        """
        prompt = [
            {
                "role": "system",
                "content": "You are a Claude Code configuration expert. Validate the provided config and suggest improvements.",
            },
            {
                "role": "user",
                "content": f"Please validate this Claude Code configuration and suggest improvements:\n\n{json.dumps(config_data, indent=2)}",
            },
        ]

        try:
            result = self.chat_completion(prompt)
            return {
                "valid": True,
                "suggestions": result.get("choices", [{}])[0].get("message", {}).get("content", ""),
            }
        except Exception as e:
            return {"valid": False, "error": str(e)}


# Initialize managers
config_manager = ClaudeConfigManager(config.get_claude_config_path())
glm_client = GLMClient(config.GLM_API_KEY, config.GLM_API_URL) if config.GLM_API_KEY else None


# --- Web Interface Routes ---

@app.route('/')
def index():
    """Render the main config editor page."""
    return render_template('index.html')


@app.route('/health')
def health():
    """Health check endpoint."""
    return jsonify({"status": "healthy", "service": "Claude Config Tool"})


# --- API Routes ---

@app.route('/api/config', methods=['GET'])
def get_config():
    """Get the current Claude configuration."""
    try:
        cfg = config_manager.read_config()
        return jsonify({"success": True, "config": cfg})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/config', methods=['POST'])
def update_config():
    """
    Update the Claude configuration.

    Expects JSON body with the configuration to write.
    """
    try:
        data = request.get_json()

        if not data:
            return jsonify({"success": False, "error": "No data provided"}), 400

        # Validate JSON structure
        json.dumps(data)

        # Write configuration
        config_manager.write_config(data)

        return jsonify({
            "success": True,
            "message": "Configuration updated successfully",
            "path": str(config_manager.config_path),
        })
    except json.JSONDecodeError as e:
        return jsonify({"success": False, "error": f"Invalid JSON: {e}"}), 400
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/config/validate', methods=['POST'])
def validate_config():
    """
    Validate configuration using GLM 4.7.

    Expects JSON body with the configuration to validate.
    """
    if not glm_client:
        return jsonify({
            "success": False,
            "error": "GLM API key not configured",
        }), 500

    try:
        data = request.get_json()

        if not data:
            return jsonify({"success": False, "error": "No data provided"}), 400

        result = glm_client.validate_config_suggestion(data)

        return jsonify({"success": True, **result})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/config/backup', methods=['POST'])
def backup_config():
    """Create a backup of the current configuration."""
    try:
        cfg = config_manager.read_config()
        backup_path = config_manager.config_path.with_suffix('.backup.json')

        with open(backup_path, 'w') as f:
            json.dump(cfg, f, indent=2)

        return jsonify({
            "success": True,
            "message": "Backup created successfully",
            "path": str(backup_path),
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@app.route('/api/models', methods=['GET'])
def list_models():
    """List available GLM models."""
    return jsonify({
        "success": True,
        "models": [
            {"id": "glm-4-plus", "name": "GLM-4 Plus", "description": "Most capable model"},
            {"id": "glm-4-0520", "name": "GLM-4 0520", "description": "Stable model"},
            {"id": "glm-4-air", "name": "GLM-4 Air", "description": "Faster, cost-effective"},
            {"id": "glm-4-flash", "name": "GLM-4 Flash", "description": "Fastest model"},
        ],
    })


# --- Error Handlers ---

@app.errorhandler(404)
def not_found(error):
    return jsonify({"success": False, "error": "Not found"}), 404


@app.errorhandler(500)
def internal_error(error):
    return jsonify({"success": False, "error": "Internal server error"}), 500


if __name__ == '__main__':
    # Validate configuration on startup
    try:
        config.validate()
    except ValueError as e:
        print(f"Configuration error: {e}")
        print("Please check your .env file and .env.example for required variables.")

    app.run(host=config.HOST, port=config.PORT, debug=config.FLASK_DEBUG)
