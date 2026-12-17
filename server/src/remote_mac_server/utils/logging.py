import logging
from typing import TYPE_CHECKING
from datetime import datetime

if TYPE_CHECKING:
    from os import PathLike


class LoggingFormatter(logging.Formatter):
    """Override `logging.Formatter` to use aware datetime objects."""

    def formatTime(self, record, datefmt=None):  # noqa: ANN001, ANN201, N802
        dt = datetime.fromtimestamp(record.created).astimezone()

        if datefmt:
            return dt.strftime(datefmt)

        return dt.isoformat(timespec="milliseconds")


def setup(
    *,
    level: int = logging.INFO,
    logfile: str | PathLike[str] | None = None,
) -> None:
    """Create the root logger and set its format and log handlers.
    Set the log level of the stderr stream handler to `level`.
    If `logfile` is given, add a handler writing to `logfile` at level
    `DEBUG`. Configure the `fastapi_error_map` logger. Configure the
    `apscheduler` logger."""

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)

    formatter = LoggingFormatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    stderr = logging.StreamHandler()
    stderr.setLevel(level)
    stderr.setFormatter(formatter)

    root_logger.addHandler(stderr)

    logging.getLogger("fastapi_error_map").setLevel(logging.DEBUG)

    logging.getLogger("apscheduler").setLevel(logging.DEBUG)

    if logfile is not None:
        file = logging.FileHandler(logfile)
        file.setLevel(logging.DEBUG)
        file.setFormatter(formatter)

        root_logger.addHandler(file)
