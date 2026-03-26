def declare_rag_topology(channel):
    channel.queue_declare(
        queue="rag_priority_queue",
        durable=True,
        arguments={"x-max-priority": 10}
       )
    channel.queue_bind(
        queue="rag_priority_queue",
        exchange="events",
        routing_key="rag.parse"
        )
    channel.queue_bind(
        queue="rag_priority_queue",
        exchange="events",
        routing_key="rag.threat_classify"
    )
