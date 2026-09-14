#MagicMock creates fake objects that record how they are used
#patch temporarily replaces real functions/classes during a test
from unittest.mock import MagicMock, patch

#Import RabbitMQ publisher and receiver classes being tested
from rmq_client.rmq_publisher import Rmq_Publisher
from rmq_client.rmq_receiver import Rmq_Receiver


#Tests that a valid message is serialized and published successfully
def test_publisher_publish_success():
    #Create fake RabbitMQ connection
    mock_connection = MagicMock()
    #Make fake connection appear open
    mock_connection.is_closed = False

    #Create a fake RabbitMQ channel
    mock_channel = MagicMock()
    #When publisher asks the connection for a channel, return the fake channel above
    mock_connection.channel.return_value = mock_channel

    #Replace the real RabbitMQ network connection with the fake one. Also prevent the publisher from starting its real background thread
    with patch(
        "rmq_client.rmq_publisher.pika.BlockingConnection",
        return_value=mock_connection
    ), patch(
        "rmq_client.rmq_publisher.threading.Thread"
    ) as mock_thread:

        #Make thread.start() do nothing during the test
        mock_thread.return_value.start.return_value = None

        #Create real publisher using mocked connection
        publisher = Rmq_Publisher(
            "localhost",
            "events"
        )

        #Run real publish() function
        result = publisher.publish(
            "test.route",
            {"message": "hello"}
        )

        #Verify publish() reports success
        assert result is True

        #Verify the publisher actually attempted a RabbitMQ publish
        mock_channel.basic_publish.assert_called_once()
        
        
#Tests that publish returns False when RabbitMQ publishing fails
def test_publisher_publish_failure_returns_false():
    mock_connection = MagicMock()
    mock_connection.is_closed = False

    mock_channel = MagicMock()
    mock_connection.channel.return_value = mock_channel
    #Simulate RabbitMQ raising an error during basic_publish()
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

        #Run real publish() function while the mocked RabbitMQ call fails
        result = publisher.publish(
            "test.route",
            {"message": "hello"}
        )

        #Verify the publisher reports failure instead of success
        assert result is False
        
        
#Tests that ensure_connection reconnects when the RabbitMQ connection is closed
def test_ensure_connection_reconnects_when_closed():
    #Replace real connect() method so no network connection occurs
    with patch.object(Rmq_Publisher, "connect") as mock_connect:
        #Create object without running its normal __init__ setup
        publisher = Rmq_Publisher.__new__(Rmq_Publisher)

        #Simulate an existing RabbitMQ connection that is closed
        publisher.connection = MagicMock()
        publisher.connection.is_closed = True
        publisher.logger = MagicMock()

        #Run connection-checking logic
        publisher.ensure_connection()

        #Verify reconnect login was triggered
        mock_connect.assert_called_once()
        
        
#Tests that close shuts down an open RabbitMQ connection
def test_publisher_close_closes_open_connection():
    #Create publisher without running its normal startup logic
    publisher = Rmq_Publisher.__new__(Rmq_Publisher)

    mock_connection = MagicMock()
    mock_connection.is_closed = False

    publisher.connection = mock_connection
    publisher.channel = MagicMock()
    publisher.logger = MagicMock()

    #Fake the publisher's stop event used by its background thread
    publisher._stop_event = MagicMock()
    #No keep-alive thread is running in this test
    publisher.keep_alive_thread = None

    #Run close() function
    publisher.close()

    #Verify the publisher signals its background work to stop
    publisher._stop_event.set.assert_called_once()
    #Verify the RabbitMQ connection was closed
    mock_connection.close.assert_called_once()

    #Verify internal references were cleared
    assert publisher.connection is None
    assert publisher.channel is None
    
    
#Tests that a valid message is passed to its handler and acknowledged
def test_receiver_callback_calls_handler_and_acks():
    #Create a fake handler function that records calls
    handler = MagicMock(spec=lambda message: None)

    #Create real receiver with one routing key/handler mapping
    receiver = Rmq_Receiver(
        "localhost",
        "events",
        {},
        {"test.route": handler}
    )

    #Fake RabbitMQ channel
    channel = MagicMock()
    #Fake RabbitMQ delivery information
    method = MagicMock()
    method.routing_key = "test.route"
    method.delivery_tag = 123

    #RabbitMQ messages arrive as bytes
    body = b'{"message": "hello"}'

    #Run receiver callback
    receiver.callback(
        channel,
        method,
        None,
        body
    )

    #Verify the JSON body was decoded and passed to the handler
    handler.assert_called_once_with(
        {"message": "hello"}
    )
    #Verify the successfully processed message was acknowledged
    channel.basic_ack.assert_called_once_with(delivery_tag=123)

    #A successful message should not be acknowledged
    channel.basic_nack.assert_not_called()
    
    
#Tests that a handler exception causes the message to be NACKed and requeued
def test_receiver_callback_nacks_when_handler_fails():
    #Handler intentionally raises an error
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

    #Run callback using failing handler
    receiver.callback(
        channel,
        method,
        None,
        body
    )

    #Failed processing should not acknowledge the message
    channel.basic_ack.assert_not_called()

    #Verify the message was not acknowlodged and placed back on the queue
    channel.basic_nack.assert_called_once_with(
        delivery_tag=456,
        requeue=True
    )
    
    
#Tests that invalid JSON is rejected before reaching the handler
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

    #Intentionally invalid JSON message
    body = b'not-valid-json'

    #Run receiver callback
    receiver.callback(
        channel,
        method,
        None,
        body
    )

    #Invalid JSON should never reach the handler
    handler.assert_not_called()
    #Invalid JSON should not be acknowledged as successfully processed
    channel.basic_ack.assert_not_called()