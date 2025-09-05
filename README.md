# LogAgent: AI-Powered Log Analyzer

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)

LogAgent is an intelligent log file analyzer that leverages Large Language Models (LLMs) to provide deep insights, automated summaries, and actionable suggestions for your log files. It supports both static analysis and real-time monitoring of log files.

## 🚀 Features

- **Multi-format Log Parsing**: Automatically detects and parses various log formats
- **LLM-powered Analysis**: Integrates with multiple LLM providers (Ollama, OpenAI, Anthropic)
- **Real-time Monitoring**: Watch log files for changes and get instant analysis
- **Directory Watching**: Monitor entire directories for log files recursively
- **New File Detection**: Automatically detect and monitor new log files as they're created
- **Multi-file Support**: Handle multiple log file formats simultaneously
- **Static Analysis**: Analyze existing log files with optional tail functionality
- **Smart Error Detection**: Identifies errors, warnings, and critical issues automatically
- **Actionable Suggestions**: Provides specific recommendations for resolving problems
- **Flexible Configuration**: YAML/JSON configuration with multi-provider support
- **Extensible Architecture**: Easily add new LLM providers or log parsers

## 📦 Installation

### From Source (Development)

```bash
# Clone the repository
git clone https://github.com/yourusername/logagent.git
cd logagent

# Install in development mode
pip install -e .

# Or install directly
pip install .
```

### Using pip (when published)

```bash
pip install logagent
```

## 🛠️ Requirements

- Python 3.8 or higher
- Dependencies (automatically installed):
  - `requests>=2.28.0`
  - `watchdog>=3.0.0`
  - `PyYAML>=6.0`
  - `python-dateutil>=2.8.0`

## 📖 Usage

### Command Line Interface

#### Single File Analysis

```bash
# Analyze a static log file
logagent /path/to/your/logfile.log

# Monitor a log file in real-time
logagent /path/to/your/logfile.log --watch

# Analyze only the last 1000 lines
logagent /path/to/your/logfile.log --tail 1000

# Specify a different LLM model
logagent /path/to/your/logfile.log --model gpt-4

# Set custom API endpoint
logagent /path/to/your/logfile.log --api-endpoint https://api.openai.com/v1
```

#### Directory Monitoring (New!)

```bash
# Watch entire directory for all log files
logagent /var/log --watch --directory

# Monitor directory with custom log patterns
logagent /var/log --watch --patterns "*.log" "*.error" "*.access"

# Non-recursive directory watching (only immediate directory)
logagent /var/log --watch --directory --no-recursive

# Directory watching with custom analysis interval
logagent /var/log --watch --directory --interval 30
```

#### Advanced Options

```bash
# Set analysis interval for watch mode (in seconds)
logagent /path/to/your/logfile.log --watch --interval 30

# Use with configuration file
logagent /path/to/your/logfile.log --config config.yaml
```

### Python API

```python
from logagent import LogAnalyzer, LogParser, LogFileWatcher, LogDirectoryWatcher

# Create an analyzer instance
analyzer = LogAnalyzer(model_name="llama3.2")

# Analyze a static file
result = analyzer.analyze_file("/path/to/logfile.log")
print(f"Summary: {result.summary}")
print(f"Errors found: {result.error_count}")

# Watch a single file for real-time analysis
analyzer.watch_file("/path/to/logfile.log", analysis_interval=60)

# Watch entire directory for log files (NEW!)
analyzer.watch_directory("/var/log", recursive=True, analysis_interval=60)

# Directory watching with custom patterns
log_patterns = {"*.log", "*.error", "*.access"}
analyzer.watch_directory("/var/log", log_patterns=log_patterns, recursive=True)
```

## ⚙️ Configuration

### Configuration File

Create a configuration file (`logagent_config.yaml`):

```yaml
llm:
  model_name: llama3.2
  api_endpoint: http://localhost:11434
  timeout: 60
  max_tokens: 1000
  api_key: null  # Set for OpenAI/Anthropic

analysis:
  watch_interval: 60
  batch_size: 50
  tail_lines_default: 1000
  enable_real_time_alerts: true
  error_threshold: 10
  warning_threshold: 20
```

### Environment Variables

```bash
# For OpenAI
export OPENAI_API_KEY=your-api-key

# For Anthropic
export ANTHROPIC_API_KEY=your-api-key

# Custom config path
export LOGBOT_CONFIG=/path/to/config.yaml
```

## 🤖 Supported LLM Providers

| Provider | Models | Setup Instructions |
|----------|--------|-------------------|
| **Ollama** | llama3.2, qwen2.5, codellama, mistral | `ollama pull <model-name>` |
| **OpenAI** | gpt-3.5-turbo, gpt-4, gpt-4-turbo | Set `OPENAI_API_KEY` environment variable |
| **Anthropic** | claude-3-sonnet, claude-3-opus | Set `ANTHROPIC_API_KEY` environment variable |

### Quick Model Setup

```bash
# Setup Ollama with Llama 3.2
brew install ollama  # macOS
ollama pull llama3.2
logagent /path/to/log --model llama3.2

# Setup with OpenAI GPT-4
export OPENAI_API_KEY=sk-...
logagent /path/to/log --model gpt-4 --api-endpoint https://api.openai.com/v1

# Setup with Anthropic Claude
export ANTHROPIC_API_KEY=sk-ant-...
logagent /path/to/log --model claude-3-sonnet --api-endpoint https://api.anthropic.com
```

## 📁 Project Structure

```
logagent/
├── logagent/
│   ├── __init__.py         # Package initialization and exports
│   ├── analyzer.py         # Main analyzer logic
│   ├── cli.py              # Command-line interface
│   ├── config.py           # Configuration management
│   ├── llm.py              # LLM client implementations
│   ├── models.py           # Data models
│   ├── parser.py           # Log parsing logic
│   └── watcher.py          # File watching functionality
├── tests/                  # Test suite
├── README.md               # This file
├── LICENSE                 # MIT License
├── setup.py                # Package setup
├── pyproject.toml          # Modern Python packaging
└── requirements.txt        # Dependencies
```

## 🧪 Development

### Setting Up Development Environment

```bash
# Clone the repository
git clone https://github.com/yourusername/logagent.git
cd logagent

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install in development mode
pip install -e ".[dev]"

# Run tests
pytest

# Run linting
flake8 logagent/
black logagent/
```

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=logagent --cov-report=html

# Run specific test file
pytest tests/test_analyzer.py
```

## 🤝 Contributing

Contributions are welcome! Please follow these steps:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

Please ensure your code:
- Follows PEP 8 style guidelines
- Includes appropriate tests
- Updates documentation as needed
- Passes all existing tests

## 📄 License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- Built with love by the LogAgent team
- Powered by amazing open-source LLM providers
- Special thanks to all contributors

## 📮 Support

For issues, questions, or suggestions:
- Open an issue on [GitHub Issues](https://github.com/yourusername/logagent/issues)
- Contact: your.email@example.com

## 🚦 Roadmap

- [x] Directory watching for multiple log files
- [x] New log file detection
- [x] Multi-file format support
- [ ] Support for more log formats (nginx, apache, syslog)
- [ ] Web UI for analysis visualization
- [ ] Export analysis results to various formats (PDF, HTML, JSON)
- [ ] Integration with popular monitoring tools
- [ ] Custom alert rules and notifications
- [ ] Performance metrics and benchmarking

---

**Note**: LogAgent is actively maintained and welcomes contributions from the community!