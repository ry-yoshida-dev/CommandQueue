# tests

## Overview

Tests of the queue. Most use the real command line with a server of their own in a temporary directory, so they never
touch the queue of the machine they run on.

## Components

| Component | Description |
| --- | --- |
| [conftest.py](conftest.py) | Fixture that gives a test a queue of its own and shuts it down. |
| [queue_harness.py](queue_harness.py) | Queue of its own, used through the real command line. |
| [stub_server.py](stub_server.py) | Server that answers wrongly or ends at once, to see what the client does. |
| [test_run.py](test_run.py) | Input, output, exit code and memory of a command. |
| [test_order.py](test_order.py) | Priorities and the memory limit. |
| [test_end.py](test_end.py) | Cancelled commands and killed clients. |
| [test_requests.py](test_requests.py) | Listing, changing and stopping the queue, and who may ask. |
| [test_client.py](test_client.py) | Interrupted clients and servers that answer wrongly. |
| [test_server.py](test_server.py) | Start, end, history and settings of the server. |
| [test_memory_estimator.py](test_memory_estimator.py) | Memory expected from earlier runs. |
| [test_process_tree.py](test_process_tree.py) | Memory and termination of a command with its descendants. |
| [test_message_channel.py](test_message_channel.py) | Messages on a connection. |
| [test_command_table.py](test_command_table.py) | Table of the commands. |
| [test_values.py](test_values.py) | Memory sizes, priorities, settings and wrong usage. |
