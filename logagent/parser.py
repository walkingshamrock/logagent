import re
from datetime import datetime
from typing import List, Optional

from .models import LogEntry


class LogParser:
    """Parses various log formats and extracts structured information"""

    # Common log level patterns
    LOG_LEVEL_PATTERNS = [
        r"\b(TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL|CRITICAL)\b",
        r"\b(EMERGENCY|ALERT|CRIT(?:ICAL)?|ERR(?:OR)?|WARNING|NOTICE|INFO|DEBUG)\b",
    ]

    # Common timestamp patterns
    TIMESTAMP_PATTERNS = [
        r"\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}",  # 2023-10-15 14:30:25
        r"\d{2}/\d{2}/\d{4}\s+\d{2}:\d{2}:\d{2}",  # 10/15/2023 14:30:25
        r"\w{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}",  # Oct 15 14:30:25
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}",  # ISO format
    ]

    def __init__(self):
        self.level_regex = re.compile(
            "|".join(self.LOG_LEVEL_PATTERNS), re.IGNORECASE
        )
        self.timestamp_regexes = [
            re.compile(pattern) for pattern in self.TIMESTAMP_PATTERNS
        ]

    def parse_timestamp(self, line: str) -> Optional[datetime]:
        """Extract timestamp from log line"""
        for regex in self.timestamp_regexes:
            match = regex.search(line)
            if match:
                timestamp_str = match.group()
                # Try different timestamp formats
                formats = [
                    "%Y-%m-%d %H:%M:%S",
                    "%m/%d/%Y %H:%M:%S",
                    "%b %d %H:%M:%S",
                    "%Y-%m-%dT%H:%M:%S",
                ]
                for fmt in formats:
                    try:
                        return datetime.strptime(timestamp_str, fmt)
                    except ValueError:
                        continue
        return None

    def extract_log_level(self, line: str) -> str:
        """Extract log level from line"""
        match = self.level_regex.search(line)
        if match:
            level = match.group().upper()
            # Normalize variations
            if level in ["WARN", "WARNING"]:
                return "WARNING"
            elif level in ["ERR", "ERROR"]:
                return "ERROR"
            elif level in ["CRIT", "CRITICAL"]:
                return "CRITICAL"
            return level
        return "INFO"  # Default level

    def parse_line(self, line: str, line_number: int) -> Optional[LogEntry]:
        """Parse a single log line"""
        line = line.strip()
        if not line:
            return None

        timestamp = self.parse_timestamp(line)
        level = self.extract_log_level(line)

        # Clean message by removing timestamp and level markers
        message = line
        if timestamp:
            message = re.sub(r"\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}", "", message)
            message = re.sub(r"\d{2}/\d{2}/\d{4}\s+\d{2}:\d{2}:\d{2}", "", message)

        # Remove brackets and level indicators
        message = re.sub(r"^\[.*?\]\s*", "", message)
        message = re.sub(
            r"\b(TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL|CRITICAL)[:]\s*",
            "",
            message,
            flags=re.IGNORECASE,
        )
        message = message.strip()

        return LogEntry(
            timestamp=timestamp,
            level=level,
            message=message,
            raw_line=line,
            line_number=line_number,
        )

    def parse_file(
        self, file_path: str, tail_lines: Optional[int] = None
    ) -> List[LogEntry]:
        """Parse a log file and return structured entries"""
        entries = []

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()

                # If tail_lines specified, only process last N lines
                if tail_lines:
                    lines = lines[-tail_lines:]
                    start_line = len(lines) - tail_lines + 1
                else:
                    start_line = 1

                for i, line in enumerate(lines, start=start_line):
                    entry = self.parse_line(line, i)
                    if entry:
                        entries.append(entry)

        except Exception as e:
            print(f"Error parsing file {file_path}: {e}")

        return entries