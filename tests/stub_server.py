import socket
from collections.abc import Callable
from threading import Thread

from command_queue import Home
from command_queue.protocol import MessageChannel, RequestEnvelope, ServerAddress


class StubServer:
    """Server that treats every connection the same way and closes it, as a broken or ending server would."""

    TOKEN: str = "stub"

    def __init__(self, home: Home, answer: Callable[[socket.socket], None]) -> None:
        self.request_count: int = 0
        self._answer: Callable[[socket.socket], None] = answer
        self._listener: socket.socket = socket.create_server((ServerAddress.HOST, 0))
        address: ServerAddress = ServerAddress(port=self._listener.getsockname()[1], token=self.TOKEN)
        _ = home.address_path.write_text(address.model_dump_json(), encoding="utf-8")
        self._thread: Thread = Thread(target=self._serve, daemon=True)
        self._thread.start()

    def close(self) -> None:
        # A connection without a request ends the thread; closing the listener would not wake it up everywhere.
        with socket.create_connection(self._listener.getsockname()):
            pass
        self._thread.join()
        self._listener.close()

    def _serve(self) -> None:
        while True:
            connection, _ = self._listener.accept()
            with MessageChannel(connection) as channel:
                if channel.receive(RequestEnvelope) is None:
                    return
                self.request_count += 1
                self._answer(connection)
