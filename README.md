# CommandQueue

## Overview

CommandQueue runs the heavy commands of one machine, such as test suites and trial runs, in priority order and within a
shared memory limit. Put `command-queue run --` in front of a command: it waits until its turn has come and enough
memory is free, then runs in place, with its own directory, environment, input, output and exit code. Terminals,
scripts and AI agents of the same user share one queue. It works on macOS, Linux and Windows.

| Priority | Starts |
| --- | --- |
| `first` | Before every other waiting command. Running commands are not interrupted. |
| `normal` | In the order of submission (default). |
| `last` | Only when no other command waits. |

A command is expected to take as much memory as its earlier runs in the same directory did. A new one is expected to take
an eighth of the physical memory; give `--memory` if it takes far more. A small command does not overtake a large one of
the same priority that waits for memory.

## Installation

```bash
uv tool install command-queue --index https://ry-yoshida-dev.github.io/python-index/simple/
```

## Usage

```bash
command-queue run -- uv run pytest -q
command-queue run --priority last --memory 6G -- uv run python train.py

command-queue list                       # running, waiting and finished commands with their peak memory
command-queue prioritize 3f2a9c first    # move a waiting command to the front
command-queue cancel 3f2a9c              # drop a waiting command or end a running one
```

The server behind the queue starts with the first command and ends when it has been idle for a while.

To change the limits, write the settings that differ from [the defaults](src/command_queue/config/default.yaml) to
`~/.command-queue/config.yaml`, and run `command-queue stop` so that the next command reads them:

```yaml
memory_capacity_mb: 10240
default_memory_mb: 1024
```

`COMMAND_QUEUE_HOME` names another directory for the settings and the history.
