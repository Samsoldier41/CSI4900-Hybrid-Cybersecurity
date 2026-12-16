"""
Shared pieces of the distributed simulator: addresses, the message
protocol and the logging used by every machine.

Protocol: every machine that receives messages is a TCP server on
127.0.0.1. A sender opens a connection, writes one JSON object followed
by a newline, reads one JSON reply line, and closes the connection
(one request = one connection, like a small RPC).

Every message sent between two machines is also appended to
results/distributed/trace.jsonl so sequence diagrams can be drawn from
real executions.
"""

import json
import os
import os
import socket
import socketserver
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.append(str(ROOT_DIR))

LOG_DIR = Path(os.environ.get("CSI4900_LOG_DIR", ROOT_DIR / "results" / "distributed"))
TRACE_FILE = LOG_DIR / "trace.jsonl"
SECURITY_LOG = LOG_DIR / "security_log.jsonl"

HOST = "127.0.0.1"
BASE_PORT = int(os.environ.get("CSI4900_BASE_PORT", "5100"))

# Machines that listen for messages, and their TCP ports
PORTS = {
    "environment": BASE_PORT + 0,
    "controller": BASE_PORT + 2,
    "actuator": BASE_PORT + 3,
    "ml": BASE_PORT + 6,
    "spark": BASE_PORT + 7,
}

# Display names used in logs and diagrams
NAMES = {
    "environment": "ENVIRONNEMENT",
    "thermostat": "M1 CAPTEUR",
    "controller": "M2 CONTROLEUR",
    "actuator": "M3 ACTIONNEUR",
    "user": "M4 UTILISATEUR",
    "attacker": "M5 ATTAQUANT",
    "ml": "M6 ML",
    "spark": "M7 SPARK",
}

COLORS = {
    "environment": "\033[37m",
    "thermostat": "\033[36m",
    "controller": "\033[1;37m",
    "actuator": "\033[33m",
    "user": "\033[32m",
    "attacker": "\033[31m",
    "ml": "\033[35m",
    "spark": "\033[34m",
}
RESET = "\033[0m"

_trace_lock = threading.Lock()


class Logger:
    """Prints timestamped lines and keeps a copy in <machine>.log."""

    def __init__(self, machine):
        self.machine = machine
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        self.file = open(LOG_DIR / f"{machine}.log", "a", buffering=1)
        self.lock = threading.Lock()

    def __call__(self, text):
        stamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        line = f"[{stamp}] {NAMES[self.machine]:<14} {text}"
        with self.lock:
            print(COLORS[self.machine] + line + RESET, flush=True)
            self.file.write(line + "\n")


def trace(sender, receiver, label, **extra):
    """Record one message exchange for the sequence diagrams."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    event = {"t": time.time(), "from": sender, "to": receiver, "label": label}
    event.update(extra)
    with _trace_lock, open(TRACE_FILE, "a") as f:
        f.write(json.dumps(event) + "\n")


def mark_scenario(name):
    """Separates scenarios in the trace (used by the demo scripts)."""
    with _trace_lock, open(TRACE_FILE, "a") as f:
        f.write(json.dumps({"t": time.time(), "scenario": name}) + "\n")


def send(sender, receiver, message, label=None, timeout=2.0, raw=None):
    """
    Send one message to a server machine and return its reply (dict).
    Raises ConnectionError if the machine is not reachable.
    raw: bytes sent instead of JSON (used by the attacker for malformed
    messages).
    """
    trace(sender, receiver, label or message.get("type", "?"))
    try:
        with socket.create_connection((HOST, PORTS[receiver]), timeout=timeout) as s:
            data = raw if raw is not None else (json.dumps(message) + "\n").encode()
            s.sendall(data)
            reply = s.makefile("r").readline()
    except OSError as e:
        raise ConnectionError(f"{receiver} unreachable: {e}") from e
    if not reply:
        raise ConnectionError(f"{receiver} closed the connection")
    return json.loads(reply)


def reply_label(sender, receiver, label, **extra):
    """Trace the reply of a server (drawn as a dashed arrow)."""
    trace(sender, receiver, label, reply=True, **extra)


def serve(machine, handler_function):
    """
    Start a threaded TCP server for a machine. handler_function receives
    the raw request line (str) and returns a dict sent back as the reply.
    """

    class Handler(socketserver.StreamRequestHandler):
        def handle(self):
            line = self.rfile.readline().decode(errors="replace")
            if not line:
                return
            if line.startswith('{"type": "PING"'):
                # connection check between processes (see connect())
                reply = {"pong": machine, "pid": os.getpid(), "port": PORTS[machine]}
            else:
                reply = handler_function(line)
            self.wfile.write((json.dumps(reply) + "\n").encode())

    class Server(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True

    server = Server((HOST, PORTS[machine]), Handler)
    return server


def listening(log, machine):
    """Startup line of a server process: its pid and TCP address."""
    log(f"processus pid {os.getpid()} en ecoute sur {HOST}:{PORTS[machine]} (TCP)")


def connect(sender, receiver, log, timeout=30.0):
    """
    Wait for another machine, then check the link with a PING message.
    Logs the address and pid of the peer, so the connection between the
    processes is visible in each terminal.
    """
    log(f"connexion a {NAMES[receiver]} ({HOST}:{PORTS[receiver]}) ...")
    if not wait_for(receiver, timeout):
        log(f"{NAMES[receiver]} injoignable apres {timeout:.0f} s")
        return False
    r = send(sender, receiver, {"type": "PING"}, label="PING")
    log(f"connexion etablie avec {NAMES[receiver]} (pid {r['pid']}, port {r['port']})")
    return True


def wait_for(machine, timeout=15.0):
    """Wait until a server machine accepts connections."""
    end = time.time() + timeout
    while time.time() < end:
        try:
            with socket.create_connection((HOST, PORTS[machine]), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.1)
    return False
