from collections.abc import Iterator
from pathlib import Path
import os

def read_lines_reverse(file_path: Path, chunk_size: int = 8192) -> Iterator[str]:
    """Yield lines from a file in reverse order without loading it into memory."""
    with file_path.open("rb") as f:

        # seek to the end of the file to determine its size
        f.seek(0, os.SEEK_END)
        position = f.tell()
        remainder = b""

        while position > 0:
            read_size = min(chunk_size, position)
            position -= read_size
            f.seek(position)
            buffer = f.read(read_size) + remainder

            lines = [l.rstrip(b"\r") for l in buffer.split(b"\n") if l]  # Filter out empty lines and remove trailing carriage returns

            # The first element is likely a partial line; save it for the next chunk
            remainder = lines.pop(0)

            for line in reversed(lines):
                if line:  # Skip empty lines (e.g., trailing newline at EOF)
                    yield line.decode("utf-8", errors="replace") # decodes to string

        if remainder:
            yield remainder.decode("utf-8", errors="replace")


if __name__ == "__main__":
    log_file_path = Path("example_logs/worker_logfmt_16kb.log")
    for line in read_lines_reverse(log_file_path):
        print(line)