import math
from threading import Lock
from typing import ClassVar
from uuid import uuid4

from python_queue import (
    Job,
    JobHandle,
    JobId,
    JobOrder,
    JobQuery,
    JobQueue,
    JobState,
    JobStore,
    OrphanPolicy,
    PydanticSerializer,
    Serializer,
)

from ..priority import Priority
from ..protocol import CommandList, CommandView, MessageChannel, RunRequest, Waiting
from ..settings import Settings
from .command_outcome import CommandOutcome
from .command_payload import CommandPayload
from .command_session import CommandSession
from .command_task import CommandTask
from .memory_estimator import MemoryEstimator


class CommandBoard:
    """Commands of this machine: those that wait, those that run within the memory limit, and the latest finished."""

    BLOCK_MB: ClassVar[int] = 128
    """Memory is shared out in blocks, which keeps the number of tasks small."""
    WAIT_NOTICE_DELAY_SECONDS: ClassVar[float] = 1.0
    SECONDS_PER_DAY: ClassVar[int] = 86_400
    UNFINISHED_STATES: ClassVar[frozenset[JobState]] = frozenset({JobState.QUEUED, JobState.RUNNING})

    def __init__(self, store: JobStore, settings: Settings) -> None:
        """
        Prepare the queue; commands run after ``start``.

        Parameters
        ----------
        store : JobStore
            Store of the commands.
        settings : Settings
            Limits of this machine.
        """
        self._estimator: MemoryEstimator = MemoryEstimator(settings.resolve_default_memory_mb())
        self._capacity_blocks: int = max(settings.resolve_memory_capacity_mb() // self.BLOCK_MB, 1)
        self._queue: JobQueue = JobQueue(
            store,
            worker_count=settings.max_running_commands,
            resources={CommandTask.MEMORY_RESOURCE: self._capacity_blocks},
            orphan_policy=OrphanPolicy.FAIL,
            retention_seconds=settings.retention_days * self.SECONDS_PER_DAY,
        )
        self._sessions: dict[str, CommandSession] = {}
        self._tasks: dict[int, CommandTask] = {}
        self._task_lock: Lock = Lock()
        self._payload_serializer: Serializer[CommandPayload] = PydanticSerializer(CommandPayload)
        self._outcome_serializer: Serializer[CommandOutcome] = PydanticSerializer(CommandOutcome)

    @property
    def is_idle(self) -> bool:
        """
        Whether no command waits or runs.

        Returns
        -------
        bool
            True if nothing is left to run.
        """
        return not self._queue.list_jobs(JobQuery(states=self.UNFINISHED_STATES, limit=1))

    def start(self) -> None:
        """
        Start running commands.

        Commands an earlier server left unfinished are dropped, as their clients submit them again.
        """
        for job in self._queue.list_jobs(JobQuery(states=frozenset({JobState.SUCCEEDED}))):
            if job.result is not None:
                self._estimator.learn(
                    self._payload_serializer.decode(job.payload),
                    self._outcome_serializer.decode(job.result).peak_memory_mb,
                )
        for job in self._queue.list_jobs(JobQuery(states=self.UNFINISHED_STATES)):
            _ = self._queue.cancel(job.job_id)
        self._queue.start()

    def stop(self) -> None:
        """Stop sharing out memory."""
        _ = self._queue.stop()

    def open_session(self, request: RunRequest, channel: MessageChannel) -> tuple[CommandSession, str]:
        """
        Queue a command.

        Parameters
        ----------
        request : RunRequest
            Command.
        channel : MessageChannel
            Connection of its client, which is told when the command starts, waits or is cancelled.

        Returns
        -------
        tuple[CommandSession, str]
            Session of the command, and the identifier of its job.
        """
        memory_mb: int = request.memory_mb or self._estimator.estimate_mb(request.directory, request.arguments)
        # A command that takes more than there is runs alone.
        blocks: int = min(math.ceil(memory_mb / self.BLOCK_MB), self._capacity_blocks)
        payload: CommandPayload = CommandPayload(
            session_id=uuid4().hex,
            arguments=request.arguments,
            directory=request.directory,
            memory_mb=blocks * self.BLOCK_MB,
        )
        session: CommandSession = CommandSession(channel)
        self._sessions[payload.session_id] = session
        handle: JobHandle[CommandOutcome] = self._queue.submit(
            self._get_task(blocks), payload, priority=request.priority.level, label=" ".join(request.arguments)
        )

        def close_session(_: object) -> None:
            self._estimator.learn(payload, session.outcome.peak_memory_mb)
            session.announce_cancellation()
            _ = self._sessions.pop(payload.session_id, None)

        handle.future.add_done_callback(close_session)
        session.announce_wait(self._describe_wait(handle, payload.memory_mb), self.WAIT_NOTICE_DELAY_SECONDS)
        return session, handle.job_id

    def abandon(self, job_id: str) -> None:
        """
        Drop a command whose client is gone if it still waits; a running one is left to end by itself.

        Parameters
        ----------
        job_id : str
            Identifier of the job.
        """
        if self._queue.get(JobId(job_id)).state is JobState.QUEUED:
            _ = self._queue.cancel(JobId(job_id))

    def cancel(self, job_id_prefix: str) -> None:
        """
        Drop a waiting command or end a running one.

        Parameters
        ----------
        job_id_prefix : str
            Start of the identifier of the job.

        Raises
        ------
        LookupError
            If the prefix does not fit exactly one unfinished command.
        """
        _ = self._queue.cancel(self._find_unfinished(job_id_prefix).job_id)

    def prioritize(self, job_id_prefix: str, priority: Priority) -> None:
        """
        Change the priority of an unfinished command.

        Parameters
        ----------
        job_id_prefix : str
            Start of the identifier of the job.
        priority : Priority
            New priority.

        Raises
        ------
        LookupError
            If the prefix does not fit exactly one unfinished command.
        """
        _ = self._queue.set_priority(self._find_unfinished(job_id_prefix).job_id, priority.level)

    def list_commands(self, finished_count: int) -> CommandList:
        """
        Show the commands.

        Parameters
        ----------
        finished_count : int
            Most finished commands to show.

        Returns
        -------
        CommandList
            Running, waiting and finished commands, in this order.
        """
        running: list[Job] = self._queue.list_jobs(JobQuery(states=frozenset({JobState.RUNNING})))
        waiting: list[Job] = self._list_waiting()
        finished: list[Job] = self._queue.list_jobs(
            JobQuery(states=JobState.finished_states(), order=JobOrder.NEWEST_FIRST, limit=finished_count)
        )
        return CommandList(
            memory_capacity_mb=self._capacity_blocks * self.BLOCK_MB,
            commands=[self._view(job) for job in (*running, *waiting, *finished)],
        )

    def _get_task(self, blocks: int) -> CommandTask:
        with self._task_lock:
            task: CommandTask | None = self._tasks.get(blocks)
            if task is None:
                task = CommandTask(blocks, self._sessions)
                self._queue.register(task)
                self._tasks[blocks] = task
            return task

    def _list_waiting(self) -> list[Job]:
        return self._queue.list_jobs(JobQuery(states=frozenset({JobState.QUEUED}), order=JobOrder.RUN_ORDER))

    def _describe_wait(self, handle: JobHandle[CommandOutcome], memory_mb: int) -> Waiting:
        waiting_ids: list[str] = [job.job_id for job in self._list_waiting()]
        return Waiting(
            job_id=handle.job_id,
            ahead_count=waiting_ids.index(handle.job_id) if handle.job_id in waiting_ids else 0,
            running_count=len(self._queue.list_jobs(JobQuery(states=frozenset({JobState.RUNNING})))),
            memory_mb=memory_mb,
        )

    def _find_unfinished(self, job_id_prefix: str) -> Job:
        matches: list[Job] = [
            job
            for job in self._queue.list_jobs(JobQuery(states=self.UNFINISHED_STATES))
            if job.job_id.startswith(job_id_prefix)
        ]
        if len(matches) != 1:
            raise LookupError(f"{len(matches)} waiting or running commands have an ID starting with {job_id_prefix!r}.")
        return matches[0]

    def _view(self, job: Job) -> CommandView:
        payload: CommandPayload = self._payload_serializer.decode(job.payload)
        outcome: CommandOutcome | None = None if job.result is None else self._outcome_serializer.decode(job.result)
        return CommandView(
            job_id=job.job_id,
            arguments=payload.arguments,
            directory=payload.directory,
            state=job.state,
            priority=Priority.from_level(job.priority),
            memory_mb=payload.memory_mb,
            peak_memory_mb=None if outcome is None else outcome.peak_memory_mb,
            exit_code=None if outcome is None else outcome.exit_code,
            submitted_at=job.created_at,
            started_at=job.started_at,
            finished_at=job.finished_at,
        )
