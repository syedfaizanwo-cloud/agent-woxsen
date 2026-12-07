"""Start a private localhost console. The URL fragment transfers the ephemeral credential."""
import errno
import os
from pathlib import Path
import secrets
import sys
import socket
import zipfile
import threading
import time
from urllib.request import urlopen
import webbrowser
from alembic import command
from alembic.config import Config
import uvicorn


def main():
    folder = Path(__file__).resolve().parent
    os.chdir(folder)
    for name in ("email","finance","database","operator"):
        os.environ["AGENTLOCK_" + name.upper() + "_TOKEN"] = secrets.token_urlsafe(40)
    command.upgrade(Config("alembic.ini"), "head")
    web = folder.parent / "frontend"
    if (web / "console.zip").is_file():
        with zipfile.ZipFile(web / "console.zip") as bundle:
            bundle.extractall(web / "out")
    if not (web / "out/index.html").exists():
        raise SystemExit("Missing dashboard bundle. Download the complete demo ZIP.")
    # Hold the socket before opening a tab so an unrelated process on this port
    # can never receive the one-time launch URL.
    with socket.socket() as listener:
        try:
            listener.bind(("127.0.0.1", 8000))
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE and getattr(exc, "winerror", None) != 10048:
                raise
            listener.bind(("127.0.0.1", 0))
        base = f"http://127.0.0.1:{listener.getsockname()[1]}"
        url = base + "/#session=" + os.environ["AGENTLOCK_OPERATOR_TOKEN"]
        listener.listen(128)
        serve(listener, base, url)


def serve(listener, base, url):
    def open_console():
        for _ in range(50):
            try:
                with urlopen(base + "/health",timeout=1) as response:
                    if response.status == 200:
                        print("\nPrivate console link (for this computer only):", url, flush=True)
                        if "--no-browser" not in sys.argv:
                            webbrowser.open(url)
                        return
            except OSError:
                time.sleep(.2)
    threading.Thread(target=open_console, daemon=True).start()
    uvicorn.Server(uvicorn.Config("app:app", access_log=False)).run(sockets=[listener])


if __name__ == "__main__":
    main()
