export type UnsubscribeFunction = () => void;

export class EventBus<TypeMap> {
    on<EventType extends keyof TypeMap>(eventType: EventType, callback: (event: TypeMap[EventType]) => void): UnsubscribeFunction {
        let callbacks = this.#callbackMap.get(eventType);
        if (!callbacks) {
            callbacks = new Set();
            this.#callbackMap.set(eventType, callbacks);
        }
        callbacks.add(callback);
        return () => this.off(eventType, callback);
    }

    off<EventType extends keyof TypeMap>(eventType: EventType, callback: (event: TypeMap[EventType]) => void): void {
        const callbacks = this.#callbackMap.get(eventType);
        if (callbacks) {
            callbacks.delete(callback);
            if (callbacks.size === 0) {
                this.#callbackMap.delete(eventType);
            }
        }
    }

    emit<EventType extends keyof TypeMap>(event: TypeMap[EventType]): void {
        const callbacks = this.#callbackMap.get((event as {type: string}).type as keyof TypeMap);
        if (callbacks) {
            callbacks.forEach(callback => callback(event));
        }
    }

    #callbackMap: Map<keyof TypeMap, Set<(event: any) => void>> = new Map();
}