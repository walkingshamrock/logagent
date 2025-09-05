
import logging
from pathlib import Path
from typing import Dict, Set, Callable, Optional
import fnmatch

from watchdog.events import FileSystemEventHandler


class LogFileWatcher(FileSystemEventHandler):
    """Watches log files for changes and triggers analysis"""

    def __init__(self, file_path: str, analyzer_callback):
        self.file_path = Path(file_path).resolve()
        self.analyzer_callback = analyzer_callback
        self.last_position = 0

        # Initialize position to end of file
        if self.file_path.exists():
            self.last_position = self.file_path.stat().st_size

    def on_modified(self, event):
        if event.is_directory:
            return

        file_path = Path(event.src_path).resolve()
        if file_path == self.file_path:
            self.process_new_lines()

    def process_new_lines(self):
        """Process new lines added to the log file"""
        try:
            if not self.file_path.exists():
                return

            current_size = self.file_path.stat().st_size
            if current_size <= self.last_position:
                return  # File was truncated or no new content

            with open(self.file_path, "r", encoding="utf-8") as f:
                f.seek(self.last_position)
                new_lines = f.readlines()
                self.last_position = f.tell()

            if new_lines:
                self.analyzer_callback(new_lines)

        except Exception as e:
            logging.error(f"Error processing new lines: {e}")


class LogDirectoryWatcher(FileSystemEventHandler):
    """Watches directories for log file changes and new log files"""

    def __init__(self, 
                 directory_path: str, 
                 analyzer_callback: Callable,
                 log_patterns: Optional[Set[str]] = None,
                 recursive: bool = True):
        self.directory_path = Path(directory_path).resolve()
        self.analyzer_callback = analyzer_callback
        self.recursive = recursive
        
        # Default log file patterns if none provided
        self.log_patterns = log_patterns or {
            '*.log', '*.txt', '*.out', '*.err', 
            '*.access', '*.error', '*.debug', '*.trace'
        }
        
        # Track file positions for incremental reading
        self.file_positions: Dict[Path, int] = {}
        
        # Initialize positions for existing log files
        self._initialize_existing_files()

    def _initialize_existing_files(self):
        """Initialize file positions for existing log files in the directory"""
        try:
            if not self.directory_path.exists() or not self.directory_path.is_dir():
                logging.warning(f"Directory does not exist: {self.directory_path}")
                return
                
            pattern = "**/*" if self.recursive else "*"
            for file_path in self.directory_path.glob(pattern):
                if file_path.is_file() and self._is_log_file(file_path):
                    # Start from end of existing files to avoid processing old content
                    self.file_positions[file_path] = file_path.stat().st_size
                    logging.info(f"Watching log file: {file_path}")
                    
        except Exception as e:
            logging.error(f"Error initializing existing files: {e}")

    def _is_log_file(self, file_path: Path) -> bool:
        """Check if a file matches any of the log file patterns"""
        filename = file_path.name.lower()
        return any(fnmatch.fnmatch(filename, pattern.lower()) for pattern in self.log_patterns)

    def on_modified(self, event):
        """Handle file modification events"""
        if event.is_directory:
            return

        file_path = Path(event.src_path)
        
        if not self._is_log_file(file_path):
            return
            
        if file_path not in self.file_positions:
            # New file detected during runtime
            self.file_positions[file_path] = 0
            logging.info(f"New log file detected: {file_path}")

        self._process_file_changes(file_path)

    def on_created(self, event):
        """Handle file creation events"""
        if event.is_directory:
            return

        file_path = Path(event.src_path)
        
        if not self._is_log_file(file_path):
            return
            
        # New log file created
        self.file_positions[file_path] = 0
        logging.info(f"New log file created: {file_path}")
        
        # Process any existing content
        self._process_file_changes(file_path)

    def on_moved(self, event):
        """Handle file move/rename events"""
        if event.is_directory:
            return
            
        old_path = Path(event.src_path)
        new_path = Path(event.dest_path)
        
        # Remove old path if it was being watched
        if old_path in self.file_positions:
            del self.file_positions[old_path]
            
        # Add new path if it's a log file
        if self._is_log_file(new_path):
            self.file_positions[new_path] = new_path.stat().st_size if new_path.exists() else 0
            logging.info(f"Log file moved/renamed: {old_path} -> {new_path}")

    def _process_file_changes(self, file_path: Path):
        """Process changes in a specific log file"""
        try:
            if not file_path.exists():
                # File was deleted
                if file_path in self.file_positions:
                    del self.file_positions[file_path]
                return

            current_size = file_path.stat().st_size
            last_position = self.file_positions.get(file_path, 0)
            
            if current_size <= last_position:
                # File was truncated or no new content
                if current_size < last_position:
                    # File was truncated, reset position
                    self.file_positions[file_path] = 0
                    logging.info(f"Log file truncated, resetting position: {file_path}")
                return

            # Read new content
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                f.seek(last_position)
                new_lines = f.readlines()
                self.file_positions[file_path] = f.tell()

            if new_lines:
                # Add file context to callback
                file_context = {
                    'file_path': str(file_path),
                    'relative_path': str(file_path.relative_to(self.directory_path)),
                    'new_lines': new_lines
                }
                self.analyzer_callback(file_context)

        except Exception as e:
            logging.error(f"Error processing file changes for {file_path}: {e}")

    def get_watched_files(self) -> Set[Path]:
        """Return set of currently watched log files"""
        return set(self.file_positions.keys())

    def add_log_pattern(self, pattern: str):
        """Add a new log file pattern to watch"""
        self.log_patterns.add(pattern)
        # Re-scan directory for files matching new pattern
        self._initialize_existing_files()

    def remove_log_pattern(self, pattern: str):
        """Remove a log file pattern"""
        if pattern in self.log_patterns:
            self.log_patterns.remove(pattern)
