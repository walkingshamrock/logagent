
import re
import json
import logging
from datetime import datetime
from typing import List, Optional, Dict

import requests

from .models import AnalysisResult, LogEntry


class LLMClient:
    """Client for interacting with various LLM models"""

    def __init__(self, model_name: str = "llama3.2", api_endpoint: Optional[str] = None):
        self.model_name = model_name
        self.api_endpoint = (
            api_endpoint or "http://localhost:11434"  # Default Ollama endpoint
        )

    def analyze_logs(
        self, log_entries: List[LogEntry], context: str = ""
    ) -> AnalysisResult:
        """Analyze log entries using LLM"""

        # Prepare log data for analysis
        log_summary = self._prepare_log_summary(log_entries)

        prompt = f"""
You are an expert log analyzer. Analyze the following log entries and provide:

1. A brief summary of the overall system health and activity
2. Count of errors, warnings, and critical issues
3. List of critical issues that need immediate attention
4. Specific suggestions for resolving problems

Context: {context}

Log Data:
{log_summary}

Please provide your analysis in JSON format with the following structure:
{{
    "summary": "Brief overview of log analysis",
    "error_count": 0,
    "warning_count": 0,
    "critical_issues": ["list of critical issues"],
    "suggestions": ["list of actionable suggestions"]
}}
"""

        try:
            # For Ollama API
            if (
                "ollama" in self.api_endpoint.lower()
                or "localhost:11434" in self.api_endpoint
            ):
                response = requests.post(
                    f"{self.api_endpoint}/api/generate",
                    json={"model": self.model_name, "prompt": prompt, "stream": False},
                    timeout=60,
                )
                response.raise_for_status()
                result = response.json()
                analysis_text = result.get("response", "")

            else:
                # Generic API call - adapt as needed for other providers
                response = requests.post(
                    self.api_endpoint,
                    json={
                        "model": self.model_name,
                        "messages": [{"role": "user", "content": prompt}],
                        "max_tokens": 1000,
                    },
                    timeout=60,
                )
                response.raise_for_status()
                result = response.json()
                analysis_text = result.get("choices", [{}])[0].get("message", {}).get("content", "")

            # Parse JSON response
            try:
                # Extract JSON from response if wrapped in markdown
                # Try multiple patterns for markdown-wrapped JSON
                json_patterns = [
                    r"```json\s*(.*?)\s*```",
                    r"```\s*json\s*(.*?)\s*```",
                    r"```\s*([\{\[].*?[\}\]])\s*```",
                    r'\{[^{}]*"summary"[^}]*\}',
                ]

                extracted_json = None
                for pattern in json_patterns:
                    json_match = re.search(pattern, analysis_text, re.DOTALL)
                    if json_match:
                        extracted_json = json_match.group(1)
                        break

                if extracted_json:
                    analysis_text = extracted_json

                # Clean up any remaining markdown or extra text
                analysis_text = analysis_text.strip()

                analysis_data = json.loads(analysis_text)

                return AnalysisResult(
                    summary=analysis_data.get("summary", "No summary provided"),
                    error_count=analysis_data.get("error_count", 0),
                    warning_count=analysis_data.get("warning_count", 0),
                    critical_issues=analysis_data.get("critical_issues", []),
                    suggestions=analysis_data.get("suggestions", []),
                    analysis_timestamp=datetime.now(),
                )

            except json.JSONDecodeError:
                # Fallback: parse text response manually
                return self._parse_text_analysis(analysis_text, log_entries)

        except Exception as e:
            logging.error(f"Error calling LLM API: {e}")
            return self._fallback_analysis(log_entries)

    def _prepare_log_summary(self, log_entries: List[LogEntry]) -> str:
        """Prepare log entries for LLM analysis"""
        if not log_entries:
            return "No log entries to analyze"

        # Count entries by level
        level_counts: Dict[str, int] = {}
        sample_entries: Dict[str, List[str]] = {"ERROR": [], "CRITICAL": [], "WARNING": [], "INFO": []}

        for entry in log_entries:
            level = entry.level
            level_counts[level] = level_counts.get(level, 0) + 1

            # Collect sample entries
            if level in sample_entries and len(sample_entries[level]) < 5:
                sample_entries[level].append(entry.message)

        # Build summary
        summary_parts = [
            f"Total log entries: {len(log_entries)}",
            (
                f"Time range: {log_entries[0].timestamp} to {log_entries[-1].timestamp}"
                if log_entries[0].timestamp and log_entries[-1].timestamp
                else "Time range: Unknown"
            ),
            "",
            "Log level distribution:",
        ]

        for level, count in sorted(level_counts.items()):
            summary_parts.append(f"  {level}: {count}")

        # Add sample entries for important levels
        for level in ["CRITICAL", "ERROR", "WARNING"]:
            if sample_entries[level]:
                summary_parts.append(f"\nSample {level} messages:")
                for msg in sample_entries[level]:
                    summary_parts.append(f"  - {msg}")

        return "\n".join(summary_parts)

    def _parse_text_analysis(
        self, text: str, log_entries: List[LogEntry]
    ) -> AnalysisResult:
        """Fallback text parsing if JSON parsing fails"""
        # Count actual errors and warnings from log entries
        error_count = sum(
            1 for entry in log_entries if entry.level in ["ERROR", "FATAL"]
        )
        warning_count = sum(1 for entry in log_entries if entry.level == "WARNING")

        return AnalysisResult(
            summary=text[:500] + "..." if len(text) > 500 else text,
            error_count=error_count,
            warning_count=warning_count,
            critical_issues=["LLM response parsing failed - manual review required"],
            suggestions=[
                "Review the log analysis manually",
                "Check LLM API configuration",
            ],
            analysis_timestamp=datetime.now(),
        )

    def _fallback_analysis(self, log_entries: List[LogEntry]) -> AnalysisResult:
        """Provide basic analysis when LLM is unavailable"""
        error_count = sum(
            1 for entry in log_entries if entry.level in ["ERROR", "FATAL", "CRITICAL"]
        )
        warning_count = sum(1 for entry in log_entries if entry.level == "WARNING")

        critical_issues = []
        if error_count > 10:
            critical_issues.append(f"High error rate: {error_count} errors detected")

        # Check for specific error patterns
        error_messages = [
            entry.message
            for entry in log_entries
            if entry.level in ["ERROR", "FATAL", "CRITICAL"]
        ]
        if any("database" in msg.lower() for msg in error_messages):
            critical_issues.append("Database connectivity issues detected")
        if any("memory" in msg.lower() for msg in error_messages):
            critical_issues.append("Memory-related errors detected")

        return AnalysisResult(
            summary=(
                f"Analyzed {len(log_entries)} log entries. "
                f"Found {error_count} errors and {warning_count} warnings. "
                f"LLM analysis unavailable - using basic pattern analysis."
            ),
            error_count=error_count,
            warning_count=warning_count,
            critical_issues=critical_issues
            or ["No critical issues detected by basic analysis"],
            suggestions=[
                "Configure LLM API for detailed analysis",
                "Review error logs manually",
            ],
            analysis_timestamp=datetime.now(),
        )
