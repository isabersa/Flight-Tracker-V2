"""Restricted device power controls."""

import os
import subprocess
import threading
import time


POWER_ACTIONS = {
    "shutdown": "poweroff",
    "restart": "reboot",
}

POWER_DELAY_SECONDS = 5


class PowerControlError(RuntimeError):
    pass


class DevicePower:

    def __init__(self):

        self.mode = os.getenv(
            "DEVICE_POWER_MODE",
            "disabled"
        ).strip().lower()

        # Unknown configurations fail safely.
        if self.mode not in {
            "disabled", "simulate", "system"
        }:

            self.mode = "disabled"

        self.lock = threading.Lock()
        self.pending = False


    def request(self, action):

        if action not in POWER_ACTIONS:

            raise ValueError("Invalid power action.")

        with self.lock:

            if self.mode == "disabled":

                raise PowerControlError(
                    "Device power controls are disabled."
                )

            if self.mode == "simulate":

                return {
                    "status": "simulated",
                    "action": action,
                    "delay_seconds": 0
                }

            if self.pending:

                raise PowerControlError(
                    "A power action is already pending."
                )

            self.pending = True

            scheduled_at = (
                time.time_ns() // 1000
                + POWER_DELAY_SECONDS * 1_000_000
            )

            command = [
                "/usr/bin/busctl",
                "--system",
                "--allow-interactive-authorization=no",
                "call",
                "org.freedesktop.login1",
                "/org/freedesktop/login1",
                "org.freedesktop.login1.Manager",
                "ScheduleShutdown",
                "st",
                POWER_ACTIONS[action],
                str(scheduled_at)
            ]

            try:

                subprocess.run(
                    command,
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=4
                )

            except subprocess.TimeoutExpired as error:

                # Do not retry: the request may have
                # reached logind before timing out.
                raise PowerControlError(
                    "Power request outcome uncertain."
                ) from error

            except (OSError, subprocess.CalledProcessError) as error:

                self.pending = False

                raise PowerControlError(
                    "Device power request failed."
                ) from error

            return {
                "status": "scheduled",
                "action": action,
                "delay_seconds": POWER_DELAY_SECONDS
            }