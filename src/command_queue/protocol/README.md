# protocol

## Overview

Messages between client and server, one JSON object per line over a local connection.

## Components

| Component | Description |
| --- | --- |
| [requests/](requests/README.md) | What clients ask for. |
| [responses/](responses/README.md) | What the server answers. |
| [message_channel.py](message_channel.py) | Connection that carries the messages. |
| [request_envelope.py](request_envelope.py) | Request with the token of the user. |
| [response_envelope.py](response_envelope.py) | Response of any kind. |
| [process_report.py](process_report.py) | What a client tells about the process of its command. |
| [command_view.py](command_view.py) | Command as shown to people. |
| [server_address.py](server_address.py) | Where the server listens. |
