import signal
from threading import Event, Thread
from types import FrameType


def stop_event() -> Event:
    """Return an event that is set once someone asks this process to stop."""
    stop = Event()

    def request_stop(_signal_number: int, _frame: FrameType | None) -> None:
        # This interrupts the main thread, which may hold the event's lock right now. Setting the
        # event here would then wait forever.
        Thread(target=stop.set).start()

    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)
    return stop
