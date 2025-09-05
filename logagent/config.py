#!/usr/bin/env python3
"""
Configuration management for Log Analyzer
"""

import os
import json
import yaml
from typing import Dict, Any, Optional
from pathlib import Path
from dataclasses import dataclass, asdict


@dataclass
class LLMConfig:
    """LLM configuration settings"""

    model_name: str = "llama3.2"
    api_endpoint: str = "http://localhost:11434"
    api_key: Optional[str] = None
    timeout: int = 60
    max_tokens: int = 1000


@dataclass
class AnalysisConfig:
    """Analysis configuration settings"""

    watch_interval: int = 60
    batch_size: int = 50
    tail_lines_default: int = 1000
    enable_real_time_alerts: bool = True
    error_threshold: int = 10
    warning_threshold: int = 20


@dataclass
class Config:
    """Main configuration container"""

    llm: LLMConfig
    analysis: AnalysisConfig

    def __post_init__(self):
        """Ensure nested configs are properly instantiated"""
        if isinstance(self.llm, dict):
            self.llm = LLMConfig(**self.llm)
        if isinstance(self.analysis, dict):
            self.analysis = AnalysisConfig(**self.analysis)


class ConfigManager:
    """Manages configuration loading and saving"""

    DEFAULT_CONFIG_FILES = [
        "log_analyzer_config.yaml",
        "log_analyzer_config.yml",
        "log_analyzer_config.json",
        "config.yaml",
        "config.yml",
        "config.json",
    ]

    def __init__(self, config_path: Optional[str] = None):
        self.config_path = config_path
        self.config = self._load_config()

    def _find_config_file(self) -> Optional[Path]:
        """Find the first available config file"""
        if self.config_path:
            path = Path(self.config_path)
            if path.exists():
                return path

        # Look in current directory and common locations
        search_paths = [
            Path.cwd(),
            Path.home() / ".config" / "log_analyzer",
            Path.home() / ".log_analyzer",
        ]

        for search_path in search_paths:
            for config_file in self.DEFAULT_CONFIG_FILES:
                config_path = search_path / config_file
                if config_path.exists():
                    return config_path

        return None

    def _load_config(self) -> Config:
        """Load configuration from file or create default"""
        config_file = self._find_config_file()

        if config_file:
            try:
                return self._load_from_file(config_file)
            except Exception as e:
                print(f"Warning: Failed to load config from {config_file}: {e}")
                print("Using default configuration.")

        return self._create_default_config()

    def _load_from_file(self, config_path: Path) -> Config:
        """Load configuration from a specific file"""
        with open(config_path, "r") as f:
            if config_path.suffix.lower() in [".yaml", ".yml"]:
                data = yaml.safe_load(f) or {}
            else:
                data = json.load(f) or {}

        # Handle environment variable substitution
        data = self._substitute_env_vars(data)

        return Config(
            llm=LLMConfig(**data.get("llm", {})),
            analysis=AnalysisConfig(**data.get("analysis", {})),
        )

    def _substitute_env_vars(self, data: Any) -> Any:
        """Recursively substitute environment variables in config"""
        if isinstance(data, dict):
            return {
                key: self._substitute_env_vars(value) for key, value in data.items()
            }
        elif isinstance(data, list):
            return [self._substitute_env_vars(item) for item in data]
        elif isinstance(data, str) and data.startswith("${basedir}") and data.endswith("}"):
            env_var = data[2:-1]
            default_value = None
            if ":" in env_var:
                env_var, default_value = env_var.split(":", 1)
            return os.getenv(env_var, default_value)
        else:
            return data

    def _create_default_config(self) -> Config:
        """Create default configuration"""
        return Config(llm=LLMConfig(), analysis=AnalysisConfig())

    def save_config(self, output_path: Optional[str] = None) -> None:
        """Save current configuration to file"""
        if output_path:
            config_path = Path(output_path)
        else:
            config_path = Path.cwd() / "log_analyzer_config.yaml"

        # Ensure directory exists
        config_path.parent.mkdir(parents=True, exist_ok=True)

        # Convert to dict
        config_dict = asdict(self.config)

        # Save as YAML
        with open(config_path, "w") as f:
            yaml.dump(config_dict, f, default_flow_style=False, indent=2)

        print(f"Configuration saved to: {config_path}")

    def update_llm_config(self, **kwargs) -> None:
        """Update LLM configuration"""
        for key, value in kwargs.items():
            if hasattr(self.config.llm, key):
                setattr(self.config.llm, key, value)

    def update_analysis_config(self, **kwargs) -> None:
        """Update analysis configuration"""
        for key, value in kwargs.items():
            if hasattr(self.config.analysis, key):
                setattr(self.config.analysis, key, value)

    def get_llm_models_config(self) -> Dict[str, Dict[str, Any]]:
        """Get predefined LLM model configurations"""
        return {
            "ollama": {
                "llama3.2": {
                    "api_endpoint": "http://localhost:11434",
                    "model_name": "llama3.2",
                    "timeout": 60,
                },
                "qwen2.5": {
                    "api_endpoint": "http://localhost:11434",
                    "model_name": "qwen2.5",
                    "timeout": 60,
                },
                "codellama": {
                    "api_endpoint": "http://localhost:11434",
                    "model_name": "codellama",
                    "timeout": 90,
                },
            },
            "openai": {
                "gpt-3.5-turbo": {
                    "api_endpoint": "https://api.openai.com/v1/chat/completions",
                    "model_name": "gpt-3.5-turbo",
                    "api_key": "${OPENAI_API_KEY}",
                    "timeout": 30,
                },
                "gpt-4": {
                    "api_endpoint": "https://api.openai.com/v1/chat/completions",
                    "model_name": "gpt-4",
                    "api_key": "${OPENAI_API_KEY}",
                    "timeout": 60,
                },
            },
            "anthropic": {
                "claude-3-sonnet": {
                    "api_endpoint": "https://api.anthropic.com/v1/messages",
                    "model_name": "claude-3-sonnet-20240229",
                    "api_key": "${ANTHROPIC_API_KEY}",
                    "timeout": 60,
                }
            },
        }

    def setup_model_config(self, provider: str, model: str) -> None:
        """Setup configuration for a specific model"""
        models_config = self.get_llm_models_config()

        if provider not in models_config:
            raise ValueError(
                f"Unknown provider: {provider}. Available: {list(models_config.keys())}"
            )

        if model not in models_config[provider]:
            raise ValueError(
                f"Unknown model for {provider}: {model}. Available: {list(models_config[provider].keys())}"
            )

        model_config = models_config[provider][model]
        self.update_llm_config(**model_config)

        print(f"Configuration updated for {provider}:{model}")

    def print_current_config(self) -> None:
        """Print current configuration"""
        print("Current Configuration:")
        print("=" * 50)

        print("\nLLM Settings:")
        print(f"  Model: {self.config.llm.model_name}")
        print(f"  Endpoint: {self.config.llm.api_endpoint}")
        print(f"  API Key: {'Set' if self.config.llm.api_key else 'Not set'}")
        print(f"  Timeout: {self.config.llm.timeout}s")
        print(f"  Max Tokens: {self.config.llm.max_tokens}")

        print("\nAnalysis Settings:")
        print(f"  Watch Interval: {self.config.analysis.watch_interval}s")
        print(f"  Batch Size: {self.config.analysis.batch_size}")
        print(f"  Default Tail Lines: {self.config.analysis.tail_lines_default}")
        print(
            f"  Real-time Alerts: {self.config.analysis.enable_real_time_alerts}"
        )
        print(f"  Error Threshold: {self.config.analysis.error_threshold}")
        print(f"  Warning Threshold: {self.config.analysis.warning_threshold}")

    def create_sample_config(
        self,
        output_path: str = "log_analyzer_config.yaml",
    ) -> None:
        """Create a sample configuration file"""
        sample_config = {
            "llm": {
                "model_name": "llama3.2",
                "api_endpoint": "http://localhost:11434",
                "api_key": None,
                "timeout": 60,
                "max_tokens": 1000,
            },
            "analysis": {
                "watch_interval": 60,
                "batch_size": 50,
                "tail_lines_default": 1000,
                "enable_real_time_alerts": True,
                "error_threshold": 10,
                "warning_threshold": 20,
            },
        }

        config_path = Path(output_path)
        with open(config_path, "w") as f:
            yaml.dump(sample_config, f, default_flow_style=False, indent=2)

        print(f"Sample configuration file created: {config_path}")
        print("Edit this file to customize your settings.")


def main():
    """CLI for configuration management"""
    import argparse

    parser = argparse.ArgumentParser(description="Log Analyzer Configuration Manager")
    parser.add_argument(
        "--show", action="store_true", help="Show current configuration"
    )
    parser.add_argument("--create-sample", help="Create sample config file")
    parser.add_argument(
        "--setup-model",
        nargs=2,
        metavar=("provider", "model"),
        help="Setup configuration for a specific model (e.g., ollama llama3.2)",
    )
    parser.add_argument(
        "--list-models", action="store_true", help="List available model configurations"
    )
    parser.add_argument("--config", help="Path to configuration file")

    args = parser.parse_args()

    config_manager = ConfigManager(args.config)

    if args.show:
        config_manager.print_current_config()

    elif args.create_sample:
        config_manager.create_sample_config(args.create_sample)

    elif args.setup_model:
        provider, model = args.setup_model
        try:
            config_manager.setup_model_config(provider, model)
            config_manager.save_config()
        except ValueError as e:
            print(f"Error: {e}")
            return 1

    elif args.list_models:
        models_config = config_manager.get_llm_models_config()
        print("Available Model Configurations:")
        print("=" * 40)

        for provider, models in models_config.items():
            print(f"\n{provider.upper()}:")
            for model_name in models:
                print(f"  - {model_name}")

    else:
        parser.print_help()


if __name__ == "__main__":
    exit(main())