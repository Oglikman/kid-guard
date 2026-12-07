"""Entry point the browser launches for native messaging; speaks length-prefixed JSON on stdin/stdout only."""
import sys

from kingate import config, launcher
from kingate.blocklist import load_blocklist
from kingate.host import HostContext, serve
from kingate.lifecycle import Connections


def main(lifecycle_dir=None, start_app=launcher.start_app) -> int:
    """Records the browser connection, makes sure the camera app is running, then serves requests until the browser disconnects."""
    connections = Connections(lifecycle_dir or config.LIFECYCLE_DIR)
    connections.register()   # before the app starts, so it finds a live connection
    try:
        try:
            start_app()
        except OSError as e:   # no camera app means no fresh state, so the browser stays strict; keep serving
            _note(f"camera app could not be started ({type(e).__name__})")
        ctx = HostContext(blocklist=load_blocklist(), log_path=config.HOST_LOG_PATH, seen_path=config.BROWSER_SEEN_PATH)
        serve(sys.stdin.buffer, sys.stdout.buffer, ctx)   # stdout must carry protocol frames only; never print()
    finally:
        connections.unregister()
    return 0


def _note(text: str) -> None:
    """Appends one line to the host's debug log, ignoring any failure."""
    try:
        with open(config.HOST_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(text + "\n")
    except OSError:
        pass


if __name__ == "__main__":
    sys.exit(main())
