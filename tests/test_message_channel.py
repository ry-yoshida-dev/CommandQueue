import socket

import pytest

from command_queue.protocol import MessageChannel, ProcessReport


def connect() -> tuple[MessageChannel, socket.socket]:
    own, other = socket.socketpair()
    return MessageChannel(own), other


def test_messages_arrive_one_by_one() -> None:
    sender, connection = connect()
    receiver: MessageChannel = MessageChannel(connection)
    reports: list[ProcessReport] = [ProcessReport(process_id=1), ProcessReport(process_id=2, exit_code=3)]
    assert all(sender.send(report) for report in reports)
    assert [receiver.receive(ProcessReport) for _ in reports] == reports
    sender.close()
    assert receiver.receive(ProcessReport) is None
    receiver.close()


def test_closed_channel_takes_no_message() -> None:
    channel, other = connect()
    channel.close()
    assert not channel.send(ProcessReport(process_id=1))
    other.close()


def test_message_cut_off_by_the_end_of_the_connection_is_dropped() -> None:
    channel, other = connect()
    other.sendall(b'{"process_id": 1}')
    other.close()
    assert channel.receive(ProcessReport) is None
    channel.close()


def test_message_of_another_type_is_refused() -> None:
    channel, other = connect()
    other.sendall(b'{"process": 1}\n')
    with pytest.raises(ValueError, match="process_id"):
        _ = channel.receive(ProcessReport)
    other.close()
    channel.close()
