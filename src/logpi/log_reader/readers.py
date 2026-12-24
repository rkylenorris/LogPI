import json
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, tzinfo
from enum import StrEnum, auto
from pathlib import Path
from typing import Any, Callable, Generator, List, Optional

from .reverse_file_reader import read_lines_reverse


@dataclass
class LogEntry:
    timestamp: datetime
    time_zone: Optional[tzinfo]
    level: str
    message: str
    metadata: dict

    def filter(self, **kwargs) -> bool:
        results: List[bool] = []

        anchor = kwargs.get('anchor_time', None)
        window = kwargs.get('time_window', None)
        level = kwargs.get('level', None)
        keyword = kwargs.get('keyword', None)

        if anchor and window:
            anchor = datetime.fromisoformat(anchor)
            window = int(window)
            results.append(self._by_time(anchor_time=anchor, time_window=window))

        if level:
            results.append(self._by_level(level=level))
        
        if keyword:
            results.append(self._by_keyword(keyword=keyword))

        return all(results)

    def _by_time(self, anchor_time: datetime, time_window: int) -> bool:
        if self.timestamp is None:
            return False
        time_diff = abs((self.timestamp - anchor_time).total_seconds())
        return time_diff <= time_window

    def _by_level(self, level: str | List[str]) -> bool:
        if isinstance(level, str):
            return self.level.lower() == level or level in self.message.lower()
        elif isinstance(level, List) and all([isinstance(lvl, str) for lvl in level if lvl.strip()]):
            return self.level.lower in [l.lower() for l in level] or any([l.lower() in self.message.lower() for l in level])
        else:
            raise ValueError(f"'{level}' is of wrong type: {type(level)}; should be str or List[str]")

    def _by_keyword(self, keyword: str | List[str]) -> bool:
        if isinstance(keyword, str):
            return keyword.lower() in self.message.lower()
        elif isinstance(keyword, List) and all([isinstance(kwrd, str) for kwrd in keyword if kwrd.strip()]):
            return any((k.lower() in self.message.lower() for k in keyword))
        else:
            raise ValueError(f"'{keyword}' is of wrong type: {type(keyword)}; should be str or List[str]")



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
    def read_logs(self, filter_params: dict[str, Any]):
        """Read logs from the specified file path."""
        raise NotImplementedError("Subclasses must implement this method.")


class LOGFMTLogReader(BaseLogReader):

    def __init__(self, file_path: Path):
        super().__init__(file_path, LogType.LOGFMT)
        self.pattern = re.compile(r'(\w+)=(?:"([^"]*)"|(.*?))(?=\s+\w+=|$)')

    def read_logs(self, filter_params: dict[str, Any]) -> Generator[LogEntry, None, None]:
        """Read logs from a LOGFMT file."""
        for line in read_lines_reverse(self.file_path, chunk_size=8192):
            match = self.pattern.search(line)
            if match:
                match = match.groupdict()
                entry_ts = datetime.fromisoformat(match.get('ts', '')) if match.get('ts') else None
                level = match.get('level', '')
                msg = match.get('msg', '')
                if not entry_ts:
                    raise ValueError(f'Entry missing timestamp: {match}')
                log_entry = LogEntry(
                    timestamp=entry_ts,
                    time_zone=entry_ts.tzinfo if entry_ts else None,
                    level=level,
                    message=msg,
                    metadata={k: v for k, v in match.items() if k not in ['ts', 'level', 'msg']}
                )
                if log_entry.filter(**filter_params):
                    yield log_entry


class SysLogReader(BaseLogReader):
    
    def __init__(self, file_path: Path):
        super().__init__(file_path, LogType.SYSLOG)
        self.timestamp_pattern = re.compile(r'(^[A-Z][a-z]{2}\s\d{2}\s\d{2}:\d{2}:\d{2})')
        self.host_pattern = re.compile(r'(\w*-\d*)')
        self.process_pattern = re.compile(r'([\w.-]+(?:\[\d+\])?:\s)')