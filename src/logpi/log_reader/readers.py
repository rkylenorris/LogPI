from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum, auto
from pathlib import Path
from typing import Optional
import json
import re
from .reverse_file_reader import read_lines_reverse


@dataclass
class LogEntry:
    timestamp: str
    level: str
    message: str
    metadata: dict


class LogType(StrEnum):

    JSONL = auto()
    NGINX = auto()
    SYSLOG = auto()
    LOGFMT = auto()


class BaseLogReader(ABC):
    """Abstract base class for log readers."""

    def __init__(self, file_path: Path, log_type: LogType):
        self.file_path: Path = file_path
        self.log_type: LogType = log_type

    @abstractmethod
    def read_logs(self, timestamp: Optional[str] = None,
                  window_size: Optional[int] = None, message_filter: Optional[str] = None):
        """Read logs from the specified file path."""
        raise NotImplementedError("Subclasses must implement this method.")


class LOGFMTLogReader(BaseLogReader):

    def __init__(self, file_path: Path):
        super().__init__(file_path, LogType.LOGFMT)
        self.pattern = re.compile(r'(\w+)=(?:"([^"]*)"|(.*?))(?=\s+\w+=|$)')

    def read_logs(self, timestamp: Optional[str] = None,
                  window_size: Optional[int] = None, message_filter: Optional[str] = None):
        """Read logs from a LOGFMT file."""
        lines = read_lines_reverse(self.file_path, chunk_size=8192)
        for line in lines:
            match = self.pattern.search(line)
            if match:
                match = dict(match.groups())
                log_entry = LogEntry(
                    timestamp=match.get('ts', ''),
                    level=match.get('level', ''),
                    message=match.get('msg', ''),
                    metadata={k: v for k, v in match.items() if k not in ['ts', 'level', 'msg']}
                )
                yield log_entry