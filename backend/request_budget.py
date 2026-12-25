"""Persistent request budget for the ADSB.lol API."""

import math
import sqlite3
import time

from contextlib import contextmanager
from pathlib import Path


# Conservative local limits.
# Format: (window name, duration in seconds, request limit).
DEFAULT_WINDOWS = (
    ("30s", 30, 18),
    ("1m", 60, 100),
    ("1h", 3600, 270),
    ("24h", 86400, 900),
)


BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULT_DB_PATH = BASE_DIR / "data" / "request_budget.sqlite3"


class RequestDeferred(Exception):
    """A request must wait until a specified timestamp."""

    def __init__(self, retry_at, reason):

        self.retry_at = retry_at
        self.reason = reason

        super().__init__(
            f"API request deferred: {reason}"
        )


class RequestBudget:

    def __init__(
        self,
        db_path=DEFAULT_DB_PATH,
        windows=DEFAULT_WINDOWS,
        clock=time.time
    ):

        self.db_path = Path(db_path)
        self.windows = tuple(windows)
        self.clock = clock

        self.longest_window = max(
            duration
            for _, duration, _ in self.windows
        )


    @contextmanager
    def _transaction(self):

        """Open a thread-safe SQLite transaction."""

        self.db_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        connection = sqlite3.connect(
            self.db_path,
            timeout=5
        )

        try:

            # Prevent simultaneous requests from bypassing
            # the budget check.
            connection.execute("BEGIN IMMEDIATE")

            connection.execute("""
                CREATE TABLE IF NOT EXISTS requests (
                    id INTEGER PRIMARY KEY,
                    requested_at REAL NOT NULL
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_requested_at
                ON requests(requested_at)
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS budget_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    cooldown_until REAL NOT NULL DEFAULT 0
                )
            """)

            connection.execute("""
                INSERT OR IGNORE INTO budget_state (
                    id,
                    cooldown_until
                )
                VALUES (1, 0)
            """)

            yield connection

            connection.commit()

        except BaseException:

            connection.rollback()
            raise

        finally:

            connection.close()


    def _inspect(self, connection, now):

        """Calculate usage and the next permitted request time."""

        # Remove request records outside every relevant window.
        connection.execute(
            """
            DELETE FROM requests
            WHERE requested_at <= ?
            """,
            (now - self.longest_window,)
        )

        timestamps = [
            row[0]
            for row in connection.execute("""
                SELECT requested_at
                FROM requests
                ORDER BY requested_at DESC
            """)
        ]

        cooldown_until = connection.execute("""
            SELECT cooldown_until
            FROM budget_state
            WHERE id = 1
        """).fetchone()[0]

        next_allowed_at = now
        reason = None

        usage = {}

        # Check whether ADSB.lol has imposed a cooldown.
        if cooldown_until > now:

            next_allowed_at = cooldown_until

            reason = "provider_cooldown"


        # Check each rolling request window.
        for name, duration, limit in self.windows:

            count = sum(
                timestamp > now - duration
                for timestamp in timestamps
            )

            usage[name] = {
                "requests": count,
                "limit": limit,
                "remaining": max(0, limit - count),
            }

            if count >= limit:

                available_at = (
                    timestamps[limit - 1] + duration
                )

                if available_at > next_allowed_at:

                    next_allowed_at = available_at

                    reason = f"local_budget_{name}"


        return {
            "allowed": next_allowed_at <= now,

            "next_allowed_at": (
                next_allowed_at
                if next_allowed_at > now
                else None
            ),

            "retry_after_s": max(
                0,
                math.ceil(next_allowed_at - now)
            ),

            "reason": reason,

            "windows": usage,
        }


    def reserve(self):

        """Reserve one request before contacting ADSB.lol."""

        with self._transaction() as connection:

            now = self.clock()

            status = self._inspect(
                connection,
                now
            )

            if status["allowed"]:

                connection.execute(
                    """
                    INSERT INTO requests (requested_at)
                    VALUES (?)
                    """,
                    (now,)
                )


        # Raise after the database transaction has finished.
        if not status["allowed"]:

            raise RequestDeferred(

                retry_at=status["next_allowed_at"],

                reason=status["reason"]
            )


        return now


    def defer_until(self, timestamp):

        """Persist an API-imposed cooldown deadline."""

        if not math.isfinite(timestamp):

            raise ValueError(
                "Invalid cooldown timestamp."
            )

        with self._transaction() as connection:

            connection.execute(
                """
                UPDATE budget_state
                SET cooldown_until = MAX(
                    cooldown_until,
                    ?
                )
                WHERE id = 1
                """,
                (timestamp,)
            )


    def get_status(self):

        """Return current usage without consuming a request."""

        with self._transaction() as connection:

            return self._inspect(
                connection,
                self.clock()
            )