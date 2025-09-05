#!/usr/bin/env python3
"""
Command-line interface for AI Log Analyzer
"""

from .analyzer import main as analyzer_main
from .config import main as config_main

def main():
    """Main entry point for log-analyzer command"""
    analyzer_main()

def config():
    """Entry point for log-analyzer-config command"""
    config_main()

if __name__ == "__main__":
    main()