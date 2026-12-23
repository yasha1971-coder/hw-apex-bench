"""Loopback server helpers for the replay launcher."""

from contextlib import ExitStack
import json
import os
import signal
import socket
import subprocess
import time
from urllib.error import URLError
from urllib.request import Request, urlopen


def ports(count):
    with ExitStack() as stack:
        listeners = [stack.enter_context(socket.socket()) for _ in range(count)]
        for listener in listeners:
            listener.bind(("127.0.0.1", 0))
        return [listener.getsockname()[1] for listener in listeners]


def request(port, path, payload=None, timeout=3):
    body = json.dumps(payload).encode() if payload is not None else None
    headers = {"Content-Type": "application/json"}
    with urlopen(Request(f"http://127.0.0.1:{port}{path}", data=body, headers=headers), timeout=timeout) as response:
        return json.load(response)


def wait_for(check, processes, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        for process in processes:
            if process.poll() is not None:
                raise RuntimeError(f"Server exited with {process.returncode}. See the local log.")
        try:
            result = check()
            if result:
                return result
        except URLError:
            pass
        time.sleep(0.5)
    raise TimeoutError("The local smoke check timed out.")


def stop(process):
    if process.poll() is not None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()
    except ProcessLookupError:
        process.wait()
