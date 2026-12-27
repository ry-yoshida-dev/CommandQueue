# client

## Overview

Client side of the queue.

## Components

| Component | Description |
| --- | --- |
| [queue_client.py](queue_client.py) | Runs commands in their turn and asks the server about the queue. |
| [connector.py](connector.py) | Connects to the server, and starts it when none runs. |
| [command_process.py](command_process.py) | Process of a command that takes the place of the client. |
| [request_rejected_error.py](request_rejected_error.py) | Error for requests the server refuses. |
| [server_start_error.py](server_start_error.py) | Error for a server that does not start. |
