from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum, auto
from pathlib import Path
from typing import Optional, Callable, Generator, Any, List
from datetime import datetime, tzinfo
import json
import re
from .reverse_file_reader import read_lines_reverse


@dataclass
class LogEntry:
    timestamp: datetime
    time_zone: Optional[tzinfo] = None
    level: str
    message: str
    metadata: dict


LogFilter = Callable[[LogEntry, *Any], bool]


class LogEntryFilter:

    @staticmethod
    def by_level(entry: LogEntry, **kwargs) -> bool:
        """Filter log entries by level."""
        level = kwargs.get('level')
        if not level:
            raise ValueError(f'Must pass keyword argument "level=" to filter.')
        if isinstance(level, str):
            return entry.level.lower() == level.lower()
        return entry.level.lower() in [l.lower() for l in level]

    @staticmethod
    def by_keyword(entry: LogEntry, **kwargs) -> bool:
        """Filter log entries by message using a keyword."""
        if kwargs.get('keyword'):
            keyword = kwargs.get('keyword')
            return keyword in entry.message.lower()
        else:
            raise ValueError(f'Must pass keyword argument "keyword=" to filter.')

    @staticmethod
    def by_time_range(entry: LogEntry, **kwargs) -> bool:
        """Filter log entries by time range."""
        anchor_time = kwargs.get('anchor_time')
        time_window = kwargs.get('time_window', 0)
        if not (anchor_time and time_window):
            raise ValueError(f'Must pass both keyword arguments "achor_time=" and "time_window=" to filter.')
        if entry.timestamp is None:
            return False
        time_diff = abs((entry.timestamp - anchor_time).total_seconds())
        return time_diff <= time_window


class LogType(StrEnum):

    JSONL = auto()
    NGINX = auto()
    SYSLOG = auto()
    LOGFMT = auto()


class BaseLogReader(ABC):
    """Abstract base class for log readers."""

    def __init__(self, file_path: Path, log_type: LogType, filter_names: list[str]):
        self.file_path: Path = file_path
        self.log_type: LogType = log_type
        self.filter_names: list[str] = filter_names

    @abstractmethod
    def read_logs(self, log_filter: Optional[LogFilter] = None):
        """Read logs from the specified file path."""
        raise NotImplementedError("Subclasses must implement this method.")


class LOGFMTLogReader(BaseLogReader):

    def __init__(self, file_path: Path, filter_names: list[str]):
        super().__init__(file_path, LogType.LOGFMT)
        self.pattern = re.compile(r'(\w+)=(?:"([^"]*)"|(.*?))(?=\s+\w+=|$)')

    def read_logs(self, log_filters: Optional[List[LogFilter]] = None) -> Generator[LogEntry, None, None]:
        """Read logs from a LOGFMT file."""
        lines = read_lines_reverse(self.file_path, chunk_size=8192)
        for line in lines:
            match = self.pattern.search(line)
            if match:
                match = dict(match.groups())
                entry_ts = datetime.fromisoformat(match.get('ts', '')) if match.get('ts') else None
                level = match.get('level', '')
                msg = match.get('msg', '')
                log_entry = LogEntry(
                    timestamp=entry_ts,
                    time_zone=entry_ts.tzinfo.tzname if entry_ts else None,
                    level=match.get('level', ''),
                    message=match.get('msg', ''),
                    metadata={k: v for k, v in match.items() if k not in ['ts', 'level', 'msg']}
                )
                if not log_filters or all(log_filter(log_entry) for log_filter in log_filters):
                    yield log_entry