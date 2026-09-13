from unittest.mock import MagicMock, patch

from rmq_client.rmq_publisher import Rmq_Publisher
from rmq_client.rmq_receiver import Rmq_Receiver


# Tests that a valid message is serialized and published successfully.
def test_publisher_publish_success():
    mock_connection = MagicMock()
    mock_connection.is_closed = False

    mock_channel = MagicMock()
    mock_connection.channel.return_value = mock_channel

    with patch(
        "rmq_client.rmq_publisher.pika.BlockingConnection",
        return_value=mock_connection
    ), patch(
        "rmq_client.rmq_publisher.threading.Thread"
    ) as mock_thread:

        mock_thread.return_value.start.return_value = None

        publisher = Rmq_Publisher(
            "localhost",
            "events"
        )

        result = publisher.publish(
            "test.route",
            {"message": "hello"}
        )

        assert result is True

        mock_channel.basic_publish.assert_called_once()
        
        
# Tests that publish returns False when RabbitMQ publishing fails.
def test_publisher_publish_failure_returns_false():
    mock_connection = MagicMock()
    mock_connection.is_closed = False

    mock_channel = MagicMock()
    mock_connection.channel.return_value = mock_channel
    mock_channel.basic_publish.side_effect = Exception("publish failed")

    with patch(
        "rmq_client.rmq_publisher.pika.BlockingConnection",
        return_value=mock_connection
    ), patch(
        "rmq_client.rmq_publisher.threading.Thread"
    ) as mock_thread:

        mock_thread.return_value.start.return_value = None

        publisher = Rmq_Publisher(
            "localhost",
            "events"
        )

        result = publisher.publish(
            "test.route",
            {"message": "hello"}
        )

        assert result is False
        
        
# Tests that ensure_connection reconnects when the RabbitMQ connection is closed.
def test_ensure_connection_reconnects_when_closed():
    with patch.object(Rmq_Publisher, "connect") as mock_connect:
        publisher = Rmq_Publisher.__new__(Rmq_Publisher)

        publisher.connection = MagicMock()
        publisher.connection.is_closed = True
        publisher.logger = MagicMock()

        publisher.ensure_connection()

        mock_connect.assert_called_once()
        
        
# Tests that ensure_connection does not reconnect when the connection is still open.
def test_ensure_connection_does_not_reconnect_when_open():
    with patch.object(Rmq_Publisher, "connect") as mock_connect:
        publisher = Rmq_Publisher.__new__(Rmq_Publisher)

        publisher.connection = MagicMock()
        publisher.connection.is_closed = False
        publisher.logger = MagicMock()

        publisher.ensure_connection()

        mock_connect.assert_not_called()
        
        
# Tests that close shuts down an open RabbitMQ connection.
def test_publisher_close_closes_open_connection():
    publisher = Rmq_Publisher.__new__(Rmq_Publisher)

    mock_connection = MagicMock()
    mock_connection.is_closed = False

    publisher.connection = mock_connection
    publisher.channel = MagicMock()
    publisher.logger = MagicMock()

    publisher._stop_event = MagicMock()
    publisher.keep_alive_thread = None

    publisher.close()

    publisher._stop_event.set.assert_called_once()
    mock_connection.close.assert_called_once()

    assert publisher.connection is None
    assert publisher.channel is None
    
    
# Tests that a valid message is passed to its handler and acknowledged.
def test_receiver_callback_calls_handler_and_acks():
    handler = MagicMock(spec=lambda message: None)

    receiver = Rmq_Receiver(
        "localhost",
        "events",
        {},
        {"test.route": handler}
    )

    channel = MagicMock()
    method = MagicMock()
    method.routing_key = "test.route"
    method.delivery_tag = 123

    body = b'{"message": "hello"}'

    receiver.callback(
        channel,
        method,
        None,
        body
    )

    handler.assert_called_once_with(
        {"message": "hello"}
    )

    channel.basic_ack.assert_called_once_with(
        delivery_tag=123
    )

    channel.basic_nack.assert_not_called()
    
    
# Tests that a handler exception causes the message to be NACKed and requeued.
def test_receiver_callback_nacks_when_handler_fails():
    def failing_handler(message):
        raise Exception("handler failed")

    receiver = Rmq_Receiver(
        "localhost",
        "events",
        {},
        {"test.route": failing_handler}
    )

    channel = MagicMock()
    method = MagicMock()
    method.routing_key = "test.route"
    method.delivery_tag = 456

    body = b'{"message": "hello"}'

    receiver.callback(
        channel,
        method,
        None,
        body
    )

    channel.basic_ack.assert_not_called()

    channel.basic_nack.assert_called_once_with(
        delivery_tag=456,
        requeue=True
    )
    
    
# Tests that invalid JSON is rejected instead of being acknowledged.
def test_receiver_callback_rejects_invalid_json():
    handler = MagicMock(spec=lambda message: None)

    receiver = Rmq_Receiver(
        "localhost",
        "events",
        {},
        {"test.route": handler}
    )

    channel = MagicMock()
    method = MagicMock()
    method.routing_key = "test.route"
    method.delivery_tag = 789

    body = b'not-valid-json'

    receiver.callback(
        channel,
        method,
        None,
        body
    )

    handler.assert_not_called()
    channel.basic_ack.assert_not_called()
    
    
# Tests that handler objects with handle_message() receive the decoded message and are ACKed.
def test_receiver_callback_calls_handle_message_method():
    handler = MagicMock()
    handler.handle_message = MagicMock()

    receiver = Rmq_Receiver(
        "localhost",
        "events",
        {},
        {"test.route": handler}
    )

    channel = MagicMock()
    method = MagicMock()
    method.routing_key = "test.route"
    method.delivery_tag = 321

    body = b'{"message": "hello"}'

    receiver.callback(
        channel,
        method,
        None,
        body
    )

    handler.handle_message.assert_called_once_with(
        {"message": "hello"}
    )

    channel.basic_ack.assert_called_once_with(
        delivery_tag=321
    )

    channel.basic_nack.assert_not_called()
    
    
# Tests that a message with no matching handler is acknowledged and discarded.
def test_receiver_callback_with_unknown_routing_key():
    receiver = Rmq_Receiver(
        "localhost",
        "events",
        {},
        {}
    )

    channel = MagicMock()
    method = MagicMock()
    method.routing_key = "unknown.route"
    method.delivery_tag = 654

    body = b'{"message": "hello"}'

    receiver.callback(
        channel,
        method,
        None,
        body
    )

    channel.basic_ack.assert_called_once_with(
        delivery_tag=654
    )

    channel.basic_nack.assert_not_called()