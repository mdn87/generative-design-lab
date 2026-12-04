"""Run practice ballots on a disposable localhost UTP service with a separate registry."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
from queue import Queue, Empty
import re
import subprocess
import tempfile
from threading import Thread

from utp_ballot import Client, cli_command


@contextmanager
def disposable_client(checkout=None):
    command = cli_command()
    if os.name == "nt" and Path(command[0]).suffix.lower() in {".cmd", ".bat"}:
        raise ValueError("Set UTP_LAB_CLI to the built UTP main.js to start a disposable Windows service.")
    with tempfile.TemporaryDirectory(prefix="lab-utp-") as folder:
        root = Path(folder)
        if checkout is None:
            checkout = root
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith("UTP_")}
        env.update(UTP_HOME=str(root / "client"), NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
        client = Client("practice", checkout, env, command)
        credential = client("token", "create", "practice")["token"]
        service = subprocess.Popen([*command, "serve", "--host", "127.0.0.1", "--port", "0"], cwd=root,
                                   env=env, stderr=subprocess.PIPE, encoding="utf-8")
        try:
            lines = Queue()
            Thread(target=lambda: lines.put(service.stderr.readline()), daemon=True).start()
            try:
                address = re.search(r"http://127\.0\.0\.1:\d+", lines.get(timeout=20))
            except Empty:
                address = None
            if not address:
                raise RuntimeError("The practice UTP service did not announce its loopback address.")
            result = subprocess.run([*command, "connect", address[0], "--json"], cwd=checkout, env=env,
                                    input=credential, capture_output=True, text=True, timeout=20)
            if result.returncode or json.loads(result.stdout)["code"]:
                raise RuntimeError("Could not connect the disposable UTP client.")
            client("init", "--name", "Practice study")
            yield client
        finally:
            service.terminate()
            try:
                service.wait(timeout=10)
            except subprocess.TimeoutExpired:
                service.kill()
                service.wait()
            service.stderr.close()
