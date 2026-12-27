# server

## Overview

Background process that decides which command may run.

## Components

| Component | Description |
| --- | --- |
| [command_server.py](command_server.py) | Accepts connections and answers requests. |
| [command_board.py](command_board.py) | Waiting, running and finished commands within the memory limit. |
| [command_session.py](command_session.py) | One submitted command, shared by its connection and its job. |
| [command_task.py](command_task.py) | Job that holds memory while a command runs. |
| [memory_estimator.py](memory_estimator.py) | Memory a command is expected to take, from its earlier runs. |
| [process_tree.py](process_tree.py) | Memory and termination of a command with its descendants. |
| [command_payload.py](command_payload.py) | Command as the job queue stores it. |
| [command_outcome.py](command_outcome.py) | How a command ended, as the job queue stores it. |
| [__main__.py](__main__.py) | Entry point of the server process. |
