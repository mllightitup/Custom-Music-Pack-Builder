from typing import Callable, List, Any

class EventBus:
    """
    Simple Event Bus for decoupled communication (e.g., logging, status updates).
    """
    _listeners: List[Callable[[str, str], Any]] = []

    @classmethod
    def subscribe(cls, callback: Callable[[str, str], Any]):
        """
        Subscribe a callback function to the event bus.
        Callback signature: (message: str, level: str)
        """
        cls._listeners.append(callback)

    @classmethod
    def emit(cls, message: str, level: str = "INFO"):
        """
        Emit a message to all subscribers.
        """
        for callback in cls._listeners:
            try:
                callback(message, level)
            except Exception as e:
                print(f"Error in EventBus listener: {e}")
