import subprocess
import sys

# In a process of its own, because it would wait forever if this went wrong.
SIGNAL_WHILE_WAITING = """
import signal
from coverlane.stop_signals import stop_event

stop = stop_event()
# wait() holds this lock for a moment, and a signal can arrive exactly then.
with stop._cond:
    signal.raise_signal(signal.SIGINT)
assert stop.wait(10)
"""


def test_a_signal_is_noticed_even_while_the_event_is_locked() -> None:
    subprocess.run([sys.executable, "-c", SIGNAL_WHILE_WAITING], check=True, timeout=20)  # noqa: S603
