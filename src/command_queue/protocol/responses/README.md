# responses

## Overview

What the server answers.

## Components

| Component | Description |
| --- | --- |
| [waiting.py](waiting.py) | The command has to wait. |
| [started.py](started.py) | The command may run. |
| [cancelled.py](cancelled.py) | The command was cancelled before it started. |
| [finished.py](finished.py) | The command ended; how much memory it took. |
| [command_list.py](command_list.py) | Commands of the queue. |
| [done.py](done.py) | The request was carried out. |
| [rejected.py](rejected.py) | The request was refused. |
