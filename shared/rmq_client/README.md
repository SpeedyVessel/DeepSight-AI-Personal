## RMQ Client Abstraction
- `rmq_publisher.py` and `rmq_receiver.py` handle all set up, connection, reconnection, ack/nack, and coordiation logic for our Rabbit MQ message broker.  
- These files will be loaded automatically inside your docker containers via:
    - `COPY shared/ /tmp/shared`
    - `RUN pip install /tmp/shared`
- If you are running locally you will need to pip install these packages so that you can import them into your code
    - `pip install -e /path/to/deepsight_ai/shared`
    - or simply `pip install -e shared` if you are already at the project root: `path/to/deepsight_ai>`
    - `-e` is an editable flag that will allow your code to see changes to this library without having to run pip install again. 

## Updating the RAG_sqlite_app queues and bindings 
- Need to update pre_declare_queue if the RAG priority queue is altered.

## Use
### RMQ Publisher
- You will need to create a 'publisher' object in your code
- You can then call this objects publish method to publish a message to the exchange
    - Instantiation
        - The publisher object takes an RMQ host and an exchange name as arguments
        - Ex: `PUBLISHER = Rmq_Publisher(RMQ_HOST, EXCHANGE_NAME)`
    - Publish Method
        - The publish method takes a routing key and a dictionary of data as arguments
        - `publish(example.rKey, DATA_DICT)`
- The publisher object can be globally scoped (see use in RAG or Data processor for examples) or passed as an argument to another class (see data collector for an example).  

### RMQ Reveiver
- You will need to create a 'receiver' object in your code
- The receiver will then run in a background thread calling your handler methods when messages are consumed
    - Instantiation
        - The receiver object takes a host, exchange, queue dict, and handler dict as arguments.  
        - The queue bindings dict contains queue names that are just for your code, the names don't matter, and a routing key.  The host, exchange, and routing key must match exactly to the routing key that a publisher is publishing to.  

        - example queue dictionary:
            ```
            queue_bindings={
                'my_queue': 'example.rkey',
                'another_queue': 'another.rkey'
            }
            ```

        - example handler dictionary:
            ```
            handlers={
                'example.rkey': 'exampleHandlerMethod()',
                'another.rkey': 'anotherHandlerMether()',
            }
            ```

        - Now you can create your receiver object:
            ```
            receiver = Rmq_Receiver(RMQ_HOST, EXCHANGE_NAME, queue_bindings, handlers)
            ```

    - Use
        - To start your receiver(s) you simply call:
            ```
            receiver.consume()
            ```
### Data Flow
- Using our example any module can publish a message to `example.rKey`.  Our receiver will get those messages and will call `exampleHandlerMethod(DATA_DICT)` once it does.  This decouples our connection logic between containers and allows for any container to publish whatever data it needs to and for any contianer to receive any message it may be interested in and execute custom logic with that data. 

## Publisher Subscriber Pattern
- RabbitMQ helps to implement the pub/sub pattern in this project. This way a publisher can send a message without knowing or caring who will receive it and a receiver can only receive messages it is interested in.

## More Info
- If changes are needed to this abstraction you can find more info on RabbitMQ here:
    - https://www.rabbitmq.com/tutorials/tutorial-one-python