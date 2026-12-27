# command_queue

## Overview

The command line, the server behind it and what they share.

## Components

| Component | Description |
| --- | --- |
| [cli/](cli/README.md) | The `command-queue` command. |
| [client/](client/README.md) | Submits commands to the server and runs them when permitted. |
| [server/](server/README.md) | Shares out the memory of the machine among the submitted commands. |
| [protocol/](protocol/README.md) | Messages between client and server. |
| [config/](config/README.md) | Default settings. |
| [settings.py](settings.py) | Limits of the queue on this machine. |
| [home.py](home.py) | Directory with the settings, history and connection details. |
| [priority.py](priority.py) | Which waiting commands start first. |
| [memory_size.py](memory_size.py) | Amounts of memory such as `512M`. |
| [__main__.py](__main__.py) | Entry point of `python -m command_queue`. |
