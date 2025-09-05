from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional
from enum import Enum


class LogLevel(Enum):
    """Log level enumeration"""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"
    UNKNOWN = "UNKNOWN"


@dataclass
class LogEntry:
    """Represents a parsed log entry"""

    timestamp: Optional[datetime]
    level: str
    message: str
    raw_line: str
    line_number: int
    
    @property
    def log_level(self) -> LogLevel:
        """Get the log level as enum"""
        try:
            return LogLevel(self.level.upper())
        except (ValueError, AttributeError):
            return LogLevel.UNKNOWN


@dataclass
class AnalysisResult:
    """Contains the analysis results from LLM"""

    summary: str
    error_count: int
    warning_count: int
    critical_issues: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)
    analysis_timestamp: datetime = field(default_factory=datetime.now)
