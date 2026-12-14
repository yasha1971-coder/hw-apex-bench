"""Transfer a bounded RunPod receipt directly to its private key holder."""

import argparse
import hashlib
import hmac
import http.client
import io
import json
import os
import re
import secrets
import subprocess
import tarfile
import tempfile
import threading
import time
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


MAX_DURATION = 3 * 60 * 60
MAX_CIPHERTEXT = 32 * 1024 * 1024
MAX_TAR = 64 * 1024 * 1024
MAX_RESULT_BYTES = MAX_TAR - 1024 * 1024
MAX_FILES = 256
ACK_GRACE = 30
RUN_ID = re.compile(r"[1-9][0-9]*-[1-9][0-9]*")
HOST = re.compile(r"[a-z0-9]+-8765\.proxy\.runpod\.net")
PATH_PART = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
SHA = re.compile(r"[0-9a-f]{64}")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *_args, **_kwargs):
        return None


class IncompleteTransfer(ValueError):
    """The proxy did not deliver the exact encrypted receipt."""


def require(ok, message):
    if not ok:
        raise ValueError(message)


def valid_member(name):
    parts = name.split("/")
    return (
        len(parts) >= 2
        and len(name) <= 240
        and parts[0] == "results"
        and all(PATH_PART.fullmatch(part) for part in parts)
        and PurePosixPath(name).as_posix() == name
    )


def checked_duration(started_at, finished_at):
    now = int(time.time())
    return (
        type(started_at) is int
        and type(finished_at) is int
        and 0 <= finished_at - started_at <= MAX_DURATION
        and started_at <= now + 120
        and finished_at <= now + 120
    )


def pack(results, output, run_id, started_at, nonce):
    finished_at = int(time.time())
    require(checked_duration(started_at, finished_at), "invalid receipt deadline")
    require(results.is_dir() and not results.is_symlink(), "invalid results directory")
    contents = {}
    total = 0
    with tarfile.open(output, "w:gz", format=tarfile.PAX_FORMAT) as archive:
        for path in sorted(results.rglob("*")):
            require(not path.is_symlink(), "symlink in results")
            if path.is_dir():
                continue
            name = "results/" + path.relative_to(results).as_posix()
            require(path.is_file() and valid_member(name), "invalid result file")
            with path.open("rb") as stream:
                payload = stream.read(MAX_RESULT_BYTES - total + 1)
            total += len(payload)
            require(total <= MAX_RESULT_BYTES and len(contents) < MAX_FILES, "receipt exceeds limits")
            contents[name] = {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
            member = tarfile.TarInfo(name)
            member.size = len(payload)
            archive.addfile(member, io.BytesIO(payload))
        require(bool(contents), "empty receipt")
        manifest = {
            "run_id": run_id,
            "started_at": started_at,
            "finished_at": finished_at,
            "ack": nonce,
            "files": contents,
        }
        payload = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("ascii")
        member = tarfile.TarInfo("receipt.json")
        member.size = len(payload)
        archive.addfile(member, io.BytesIO(payload))


def validate(archive_path, run_id):
    require(0 < archive_path.stat().st_size <= MAX_CIPHERTEXT, "invalid archive size")
    gzip = zlib.decompressobj(16 + zlib.MAX_WBITS)
    plain = gzip.decompress(archive_path.read_bytes(), MAX_TAR + 1)
    require(gzip.eof and not gzip.unused_data and len(plain) <= MAX_TAR, "invalid receipt gzip")
    data = {}
    manifest = None
    with tarfile.open(fileobj=io.BytesIO(plain), mode="r:") as archive:
        for member in archive:
            require(member.isfile() and type(member.size) is int and member.size >= 0, "invalid tar member")
            name = member.name
            if name == "receipt.json":
                require(manifest is None and member.size <= 64 * 1024, "invalid manifest")
                manifest = json.load(archive.extractfile(member))
            else:
                require(valid_member(name) and name not in data and len(data) < MAX_FILES, "invalid result path")
                payload = archive.extractfile(member).read()
                require(len(payload) == member.size, "incomplete tar member")
                data[name] = {"bytes": len(payload), "sha256": hashlib.sha256(payload).hexdigest()}
    require(isinstance(manifest, dict) and manifest.get("run_id") == run_id, "receipt run differs")
    require(checked_duration(manifest.get("started_at"), manifest.get("finished_at")), "invalid receipt deadline")
    nonce = manifest.get("ack")
    require(isinstance(nonce, str) and SHA.fullmatch(nonce), "invalid acknowledgement nonce")
    require(bool(data) and manifest.get("files") == data, "receipt manifest differs")
    return nonce.encode("ascii")


def openssl(executable, args):
    subprocess.run([executable, "cms", "-binary", *args], check=True, timeout=60,
                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def serve_ciphertext(ciphertext, nonce, port, wait_seconds, bind="0.0.0.0", *, worker_ok):
    digest = hashlib.sha256(ciphertext).hexdigest()
    lock = threading.Lock()
    acknowledged_at = None

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(10)
            super().setup()

        def log_message(self, *_args):
            pass

        def reply(self, status, body=b"", digest=None):
            self.send_response(status)
            self.send_header("Content-Type", "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            if digest is not None:
                self.send_header("X-Receipt-SHA256", digest)
            self.end_headers()
            try:
                self.wfile.write(body)
            except OSError:
                pass

        def do_GET(self):
            if self.path == "/receipt.cms":
                self.reply(200, ciphertext, digest)
            elif self.path == "/status":
                with lock:
                    status = b"ready\n"
                    if acknowledged_at is not None:
                        status = b"acknowledged\n" if worker_ok else b"acknowledged-failed\n"
                self.reply(200, status)
            else:
                self.reply(404)

        def do_POST(self):
            nonlocal acknowledged_at
            if self.path != "/ack":
                self.reply(404)
                return
            if self.headers.get("Content-Length") != str(len(nonce)):
                self.reply(400)
                return
            if not hmac.compare_digest(self.rfile.read(len(nonce)), nonce):
                self.reply(403)
                return
            with lock:
                if acknowledged_at is None:
                    acknowledged_at = time.monotonic()
            self.reply(204)

    class Server(ThreadingHTTPServer):
        def handle_error(self, *_args):
            pass

    deadline = time.monotonic() + wait_seconds
    with Server((bind, port), Handler) as server:
        server.timeout = 1
        while time.monotonic() < deadline:
            with lock:
                if acknowledged_at is not None and time.monotonic() >= acknowledged_at + ACK_GRACE:
                    return True
            server.handle_request()
    with lock:
        return acknowledged_at is not None


def serve(args):
    nonce = secrets.token_hex(32)
    worker_ok = json.loads((args.results / "state.json").read_bytes()) == {"status": 0}
    with tempfile.TemporaryDirectory() as directory:
        directory = Path(directory)
        archive, encrypted = directory / "receipt.tar.gz", directory / "receipt.cms"
        pack(args.results, archive, args.run_id, args.started_at, nonce)
        openssl(args.openssl, ["-encrypt", "-aes-256-gcm", "-in", str(archive), "-outform", "DER",
                               "-out", str(encrypted), str(args.recipient)])
        require(0 < encrypted.stat().st_size <= MAX_CIPHERTEXT, "invalid ciphertext size")
        seconds = min(args.wait_seconds, args.started_at + MAX_DURATION - time.time())
        return serve_ciphertext(encrypted.read_bytes(), nonce.encode("ascii"), args.port, seconds,
                                worker_ok=worker_ok)


def read_ciphertext(opener, endpoint):
    with opener.open(endpoint + "/receipt.cms", timeout=25) as response:
        length = response.headers.get("Content-Length", "")
        digest = response.headers.get("X-Receipt-SHA256", "")
        require(response.status == 200 and length.isascii() and length.isdecimal()
                and 0 < int(length) <= MAX_CIPHERTEXT and SHA.fullmatch(digest), "invalid HTTPS headers")
        ciphertext = response.read(MAX_CIPHERTEXT + 1)
        if len(ciphertext) != int(length) or hashlib.sha256(ciphertext).hexdigest() != digest:
            raise IncompleteTransfer("encrypted receipt incomplete")
        return ciphertext


def retry(operation, deadline):
    while time.monotonic() < deadline:
        try:
            return operation()
        except HTTPError as error:
            if error.code not in {404, 425, 429, 502, 503, 504, 520, 521, 522, 523, 524}:
                raise
        except (OSError, URLError, http.client.IncompleteRead, IncompleteTransfer):
            pass
        time.sleep(5)
    raise TimeoutError("receipt transfer window closed")


def acknowledge(opener, endpoint, nonce):
    request = Request(endpoint + "/ack", data=nonce, method="POST",
                      headers={"Content-Type": "application/octet-stream"})
    with opener.open(request, timeout=15) as response:
        require(response.status == 204, "acknowledgement rejected")


def save_verified(source, destination):
    with source.open("r+b") as stream:
        stream.flush()
        os.fsync(stream.fileno())
    try:
        os.link(source, destination)
    except FileExistsError:
        require(not destination.is_symlink() and destination.is_file()
                and destination.stat().st_size == source.stat().st_size
                and destination.read_bytes() == source.read_bytes(), "destination already holds a different file")


def receive(args):
    endpoint = "https://" + args.host
    opener = build_opener(NoRedirect())
    opener.addheaders = [("User-Agent", "hw-apex-bench-gpu/1")]
    deadline = time.monotonic() + args.wait_seconds
    with tempfile.TemporaryDirectory(dir=args.output.parent) as directory:
        directory = Path(directory)
        archive, encrypted = directory / "receipt.tar.gz", directory / "receipt.cms"
        ciphertext = retry(lambda: read_ciphertext(opener, endpoint), deadline)
        encrypted.write_bytes(ciphertext)
        openssl(args.openssl, ["-decrypt", "-inform", "DER", "-in", str(encrypted),
                               "-recip", str(args.recipient), "-inkey", str(args.key), "-out", str(archive)])
        nonce = validate(archive, args.run_id)
        save_verified(archive, args.output)
        retry(lambda: acknowledge(opener, endpoint, nonce), deadline)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subcommands = parser.add_subparsers(dest="command", required=True)
    sender = subcommands.add_parser("serve")
    sender.add_argument("--results", required=True, type=Path)
    sender.add_argument("--started-at", required=True, type=int)
    sender.add_argument("--port", default=8765, type=int)
    receiver = subcommands.add_parser("receive")
    receiver.add_argument("--host", required=True)
    receiver.add_argument("--key", required=True, type=Path)
    receiver.add_argument("--output", required=True, type=Path)
    for subparser, default in ((sender, 900), (receiver, 10400)):
        subparser.add_argument("--recipient", required=True, type=Path)
        subparser.add_argument("--run-id", required=True)
        subparser.add_argument("--wait-seconds", type=int, default=default)
        subparser.add_argument("--openssl", default="openssl")
    args = parser.parse_args()
    if not RUN_ID.fullmatch(args.run_id) or not 0 < args.wait_seconds <= MAX_DURATION:
        parser.error("invalid receipt run identity or wait duration")
    if args.command == "receive" and not HOST.fullmatch(args.host):
        parser.error("expected a RunPod HTTPS proxy hostname")
    try:
        ok = serve(args) if args.command == "serve" else receive(args)
    except (OSError, ValueError, tarfile.TarError, subprocess.SubprocessError, zlib.error,
            http.client.HTTPException):
        ok = False
    print("PASS" if ok else "FAIL", flush=True)
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
