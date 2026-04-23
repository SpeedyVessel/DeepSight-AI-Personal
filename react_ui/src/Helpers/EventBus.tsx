// Destructor returned by 'on' for use in useEffect.
export type UnsubscribeFunction = () => void;

// A simple event bus implementation that allows components to subscribe to and emit events. 
// This is used for communication between components that don't have a direct parent-child relationship, 
// such as the MapDataStore emitting an event when a marker is added so that the OverlayInputFields can update the MGRS input field accordingly.
export class EventBus<TypeMap> {
    // Adds a listener. Returns a destructor (intended for use as in a useEffect)
    on<EventType extends keyof TypeMap>(eventType: EventType, callback: (event: TypeMap[EventType]) => void): UnsubscribeFunction {
        let callbacks = this.#callbackMap.get(eventType);
        if (!callbacks) {
            callbacks = new Set();
            this.#callbackMap.set(eventType, callbacks);
        }
        callbacks.add(callback);
        return () => this.off(eventType, callback);
    }

    // Removes a listener.
    off<EventType extends keyof TypeMap>(eventType: EventType, callback: (event: TypeMap[EventType]) => void): void {
        const callbacks = this.#callbackMap.get(eventType);
        if (callbacks) {
            callbacks.delete(callback);
            if (callbacks.size === 0) {
                this.#callbackMap.delete(eventType);
            }
        }
    }

    // Emits an event.
    emit<EventType extends keyof TypeMap>(event: TypeMap[EventType]): void {
        const callbacks = this.#callbackMap.get((event as {type: string}).type as keyof TypeMap);
        if (callbacks) {
            callbacks.forEach(callback => callback(event));
        }
    }

    #callbackMap: Map<keyof TypeMap, Set<(event: any) => void>> = new Map();
}