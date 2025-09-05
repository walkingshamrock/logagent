import argparse
import logging
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import List, Optional

from .llm import LLMClient
from .models import AnalysisResult, LogEntry
from .parser import LogParser
from .watcher import LogDirectoryWatcher
from watchdog.observers import Observer


class LogAnalyzer:
    """Main log analyzer class"""

    def __init__(self, model_name: str = "llama3.2", api_endpoint: Optional[str] = None):
        self.parser = LogParser()
        self.llm_client = LLMClient(model_name, api_endpoint)
        self.logger = self._setup_logger()

    def _setup_logger(self) -> logging.Logger:
        """Setup logging for the analyzer"""
        logger = logging.getLogger("log_analyzer")
        logger.setLevel(logging.INFO)

        handler = logging.StreamHandler()
        formatter = logging.Formatter(
            "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)

        return logger

    def analyze_file(
        self,
        file_path: str,
        tail_lines: Optional[int] = None,
    ) -> AnalysisResult:
        """Analyze a static log file"""
        self.logger.info(f"Analyzing log file: {file_path}")

        entries = self.parser.parse_file(file_path, tail_lines)
        if not entries:
            self.logger.warning("No log entries found to analyze")
            return AnalysisResult(
                summary="No log entries found",
                error_count=0,
                warning_count=0,
                critical_issues=["No log entries to analyze"],
                suggestions=[
                    "Check if log file exists and contains valid log entries"
                ],
            )

        context = f"Analyzing {len(entries)} entries from {file_path}"
        if tail_lines:
            context += f" (last {tail_lines} lines)"

        result = self.llm_client.analyze_logs(entries, context)
        self.logger.info(
            f"Analysis complete: {result.error_count} errors, "
            f"{result.warning_count} warnings"
        )

        return result

    def watch_file(self, file_path: str, analysis_interval: int = 60):
        """Watch a log file for changes and analyze new entries"""
        self.logger.info(f"Starting to watch log file: {file_path}")

        file_path_obj = Path(file_path).resolve()
        if not file_path_obj.exists():
            self.logger.error(f"Log file does not exist: {file_path_obj}")
            return

        # Initialize file position tracking
        last_position = file_path_obj.stat().st_size
        new_lines_buffer = []
        last_analysis = datetime.now()

        self.logger.info("File watcher started. Press Ctrl+C to stop.")

        try:
            while True:
                # Check for new content using polling
                try:
                    current_size = file_path_obj.stat().st_size
                    if current_size > last_position:
                        # Read new lines
                        with open(file_path_obj, "r", encoding="utf-8") as f:
                            f.seek(last_position)
                            new_lines = f.readlines()
                            last_position = f.tell()

                        if new_lines:
                            new_lines_buffer.extend(new_lines)

                            # Trigger analysis if interval has passed or buffer is large
                            now = datetime.now()
                            elapsed = (now - last_analysis).total_seconds()

                            if (
                                elapsed >= analysis_interval
                                or len(new_lines_buffer) >= 50
                            ):
                                if new_lines_buffer:
                                    # Parse new lines
                                    entries = []
                                    for i, line in enumerate(new_lines_buffer):
                                        entry = self.parser.parse_line(line, i + 1)
                                        if entry:
                                            entries.append(entry)

                                    if entries:
                                        context = f"Real-time analysis of {len(entries)} new log entries"
                                        result = self.llm_client.analyze_logs(
                                            entries, context
                                        )

                                        # Print analysis results
                                        self.print_analysis_result(result)

                                    new_lines_buffer = []
                                    last_analysis = now

                except Exception as e:
                    self.logger.error(f"Error checking file: {e}")

                # Poll every second
                time.sleep(1)

        except KeyboardInterrupt:
            self.logger.info("Stopping file watcher...")

    def watch_directory(self, directory_path: str, 
                       log_patterns: Optional[set] = None,
                       recursive: bool = True,
                       analysis_interval: int = 60):
        """Watch a directory for log file changes and analyze new entries"""
        self.logger.info(f"Starting to watch directory: {directory_path}")
        
        dir_path = Path(directory_path).resolve()
        if not dir_path.exists() or not dir_path.is_dir():
            self.logger.error(f"Directory does not exist: {dir_path}")
            return

        # Buffer for collecting new log entries from multiple files
        new_entries_buffer = []
        last_analysis = datetime.now()

        def directory_callback(file_context):
            """Callback function for processing new log entries from directory watcher"""
            nonlocal new_entries_buffer, last_analysis
            
            file_path = file_context['file_path']
            relative_path = file_context['relative_path']
            new_lines = file_context['new_lines']
            
            self.logger.debug(f"Processing {len(new_lines)} new lines from {relative_path}")
            
            # Parse new lines
            entries = []
            for i, line in enumerate(new_lines):
                entry = self.parser.parse_line(line, i + 1)
                if entry:
                    # Add file context to entry
                    entry.source_file = relative_path
                    entries.append(entry)

            if entries:
                new_entries_buffer.extend(entries)

                # Trigger analysis if interval has passed or buffer is large
                now = datetime.now()
                elapsed = (now - last_analysis).total_seconds()

                if elapsed >= analysis_interval or len(new_entries_buffer) >= 100:
                    if new_entries_buffer:
                        context = f"Real-time analysis of {len(new_entries_buffer)} new log entries from directory {directory_path}"
                        result = self.llm_client.analyze_logs(new_entries_buffer, context)

                        # Print analysis results with file context
                        self.print_directory_analysis_result(result, new_entries_buffer)

                        new_entries_buffer = []
                        last_analysis = now

        # Create directory watcher
        directory_watcher = LogDirectoryWatcher(
            directory_path=directory_path,
            analyzer_callback=directory_callback,
            log_patterns=log_patterns,
            recursive=recursive
        )

        # Create observer and start watching
        observer = Observer()
        observer.schedule(directory_watcher, str(dir_path), recursive=recursive)
        observer.start()

        watched_files = directory_watcher.get_watched_files()
        self.logger.info(f"Directory watcher started. Monitoring {len(watched_files)} log files. Press Ctrl+C to stop.")
        
        if watched_files:
            self.logger.info("Watching files:")
            for file_path in sorted(watched_files):
                rel_path = file_path.relative_to(dir_path)
                self.logger.info(f"  - {rel_path}")

        try:
            while True:
                # Check if any new files were added
                current_watched = directory_watcher.get_watched_files()
                if len(current_watched) != len(watched_files):
                    new_files = current_watched - watched_files
                    if new_files:
                        self.logger.info(f"Detected {len(new_files)} new log files:")
                        for file_path in sorted(new_files):
                            rel_path = file_path.relative_to(dir_path)
                            self.logger.info(f"  + {rel_path}")
                    watched_files = current_watched

                time.sleep(5)  # Check for new files every 5 seconds

        except KeyboardInterrupt:
            self.logger.info("Stopping directory watcher...")
        finally:
            observer.stop()
            observer.join()

    def print_directory_analysis_result(self, result: AnalysisResult, entries: List[LogEntry]):
        """Print formatted analysis results with file source information"""
        print(f"\n{'='*60}")
        print(
            f"📊 DIRECTORY LOG ANALYSIS REPORT - "
            f"{result.analysis_timestamp.strftime('%Y-%m-%d %H:%M:%S')}"
        )
        print(f"{'='*60}")

        # Count entries by source file
        file_counts = {}
        for entry in entries:
            source = getattr(entry, 'source_file', 'unknown')
            file_counts[source] = file_counts.get(source, 0) + 1

        print(f"\n📁 Source Files:")
        for source_file, count in sorted(file_counts.items()):
            print(f"   📄 {source_file}: {count} entries")

        print(f"\n📈 Summary:")
        print(f"   {result.summary}")

        print(f"\n📊 Statistics:")
        print(f"   ❌ Errors: {result.error_count}")
        print(f"   ⚠️  Warnings: {result.warning_count}")

        if result.critical_issues:
            print(f"\n🚨 Critical Issues:")
            for i, issue in enumerate(result.critical_issues, 1):
                print(f"   {i}. {issue}")

        if result.suggestions:
            print(f"\n💡 Suggestions:")
            for i, suggestion in enumerate(result.suggestions, 1):
                print(f"   {i}. {suggestion}")

        print(f"\n{'='*60}")

    def print_analysis_result(self, result: AnalysisResult):
        """Print formatted analysis results"""
        print(f"\n{'='*60}")
        print(
            f"📊 LOG ANALYSIS REPORT - "
            f"{result.analysis_timestamp.strftime('%Y-%m-%d %H:%M:%S')}"
        )
        print(f"{'='*60}")

        print(f"\n📈 Summary:")
        print(f"   {result.summary}")

        print(f"\n📊 Statistics:")
        print(f"   ❌ Errors: {result.error_count}")
        print(f"   ⚠️  Warnings: {result.warning_count}")

        if result.critical_issues:
            print(f"\n🚨 Critical Issues:")
            for i, issue in enumerate(result.critical_issues, 1):
                print(f"   {i}. {issue}")

        if result.suggestions:
            print(f"\n💡 Suggestions:")
            for i, suggestion in enumerate(result.suggestions, 1):
                print(f"   {i}. {suggestion}")

        print(f"\n{'='*60}")

def main():
    """Main CLI interface for the analyzer"""
    parser = argparse.ArgumentParser(description="AI-powered Log Analyzer")
    parser.add_argument("path", help="Path to the log file or directory to analyze")
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Enable continuous monitoring mode instead of one-time analysis",
    )
    parser.add_argument(
        "--directory",
        action="store_true",
        help="Treat path as directory and watch all log files recursively",
    )
    parser.add_argument(
        "--model",
        default="llama3.2",
        help="LLM model to use for analysis (default: llama3.2)",
    )
    parser.add_argument(
        "--api-endpoint",
        default="http://localhost:11434",
        help="LLM API endpoint (default: http://localhost:11434 for Ollama)",
    )
    parser.add_argument(
        "--tail",
        type=int,
        help="For static mode: analyze only the last N lines of the file",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=60,
        help="For watch mode: analysis interval in seconds (default: 60)",
    )
    parser.add_argument(
        "--patterns",
        nargs="+",
        help="Log file patterns to watch in directory mode (e.g., '*.log' '*.txt')",
    )
    parser.add_argument(
        "--no-recursive",
        action="store_true",
        help="Disable recursive directory watching (only watch immediate directory)",
    )

    args = parser.parse_args()

    # Initialize analyzer
    analyzer = LogAnalyzer(model_name=args.model, api_endpoint=args.api_endpoint)

    # Determine if we're working with a directory
    path_obj = Path(args.path)
    is_directory = args.directory or (path_obj.exists() and path_obj.is_dir())

    if args.watch:
        # Continuous monitoring
        try:
            if is_directory:
                # Directory watching mode
                log_patterns = set(args.patterns) if args.patterns else None
                recursive = not args.no_recursive
                analyzer.watch_directory(
                    args.path, 
                    log_patterns=log_patterns,
                    recursive=recursive,
                    analysis_interval=args.interval
                )
            else:
                # File watching mode
                analyzer.watch_file(args.path, args.interval)
        except KeyboardInterrupt:
            print("\nAnalysis stopped by user.")
    else:
        # One-time analysis (default)
        if is_directory:
            print(f"Error: Directory analysis requires --watch mode. Use --watch --directory for directory monitoring.")
            sys.exit(1)
        else:
            result = analyzer.analyze_file(args.path, args.tail)
            analyzer.print_analysis_result(result)

if __name__ == "__main__":
    main()
