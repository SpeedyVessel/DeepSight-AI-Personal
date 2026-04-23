import { useSyncExternalStore } from "react";
import { EventBus } from "../Helpers";

// todo design improvement: useDataStoreValue could return a tuple for setters, similar to useState

// Used by useDataStoreValue to listen for changes.
export type DataStoreListener = () => void;

// The base type of any state object that a data store uses.
export interface StateInterfaceBase {
    readonly name: string;
}

// Base class for external data store that holds state for a specific domain (chat, map, navigation, etc)
// There should only be one instance per domain. A good pattern is that 'final' subclasses should have private constructors and a static
//  'Initialize' function that passes an instance of itself to DataStoreBase, then call that function in App.tsx. It should be idempotent.
// Subclasses should implement commands for state mutation and event emission.
//  - Events are no longer strictly necessary anymore, since state changes are communicated through `useSyncExternalStore` (or its associate `use` wrapper),
//      but they are needed when accurate side effects are needed. For instance, the chat data store will cause dependent components to update
//      when a chat is added, removed, or otherwise changed, and those dependent components could just use a `useEffect` to react to a generic 
//      change in the chat array. But if they need to know exactly if something was added, removed, or modified and which chat was actually changed,
//      they would use `onEvent` instead. The alternative would be a bunch of ugly record keeping or deferred updates, which is not great.
//  - Events should be emitted after the state change, if at all (after the call to setState or updateState).
//  - Event callbacks should ideally be idempotent (they shouldn't cause changes to the data store), though it's fine if they aren't,
//      just be careful about cycles in the event graph. This could be enforced with a control variable down the line if we really wanted to.
//  - Commands for state mutation should create new, shallow-copied objects. React's compare-by-reference still applies since it renders directly
//      based on state. This means that the `_state` object should always change references when it updates, as well as any fields that change.
//  - Commands can return whether the mutation was accepted (like an error code or boolean), or nothing at all; it shouldn't return the result of the mutation. 
//      This is to avoid a double-notification for components that need to be aware of exact changes via events and may cause exact changes.
//  - Commands should also be idempotent, unless there's a good reason for them not to be. An example of a command that isn't idempotent is 'toggleActiveRoute'
//      in the NavigationDataStore, which toggles whether a route is active or not. By design, this command isn't idempotent. The reason we want idempotency
//      is to avoid issues with components that may call the same command multiple times in a row due to re-renders or effects, and we don't want that to 
//      cause unintended consequences, but things like the toggleActiveRoute command are fine since we intentionally want it to toggle if the input is the same.
//  - Use `setState` and `updateState` to interact with the state object in subclasses.
//  - You can add getters for individual state fields that other components may be interested in, but make sure the result is immutable (readonly or better).
//  - The StateInterface should only contain data, not functions.
//  - Use caution when using convenience getters in side effects, as they can hide hide state dependencies. They're fine to use elsewhere though.
//      - Commands that use those convenience getters are also safe to use everywhere.
//  - DataStore classes should generally not depend on each other; this is to avoid cycles. If you need them to 'interact', try to make the component do the interactions
//      rather than code the data stores to interact with each other. If two or more data stores must interact, be weary of cycles; try to only use getters and not
//      setters.
// Dependent components should use the `subscribe` function with `useSyncExternalStore` (or its associate `use` wrapper) for state sync, and
// use events for accurate side effects. Remember to use a selector with `useSyncExternalStore` (or its associate `use` wrapper) to retrieve parts of the
// state as needed for efficient rendering. See existing usages for examples.
export class DataStoreBase<StateInterface extends StateInterfaceBase, EventTypeMap = {}> {
    protected constructor(DefaultConstructedStateInterface: StateInterface) {
        this._state = DefaultConstructedStateInterface;
        this.onEvent = this._bus.on.bind(this._bus);
        this.offEvent = this._bus.off.bind(this._bus);
        this.emitEvent = this._bus.emit.bind(this._bus); 
    }

    // Subscribe to an event. Returns an unsubscribe function (best used in a useEffect).
    onEvent: EventBus<EventTypeMap>["on"];

    // Unsubscribe from an event.
    offEvent: EventBus<EventTypeMap>["off"];

    // DO NOT USE DIRECTLY. Subscribe to state changes. Use `useDataStoreValue` instead for components.
    subscribe = (listener: DataStoreListener) => {
        this._listeners.add(listener); 
        return () => this._listeners.delete(listener);
    }

    // Get the current state. Do not mutate (treat as immutable). Use `useDataStoreValue` in components for reactive updates.
    getState = (): Readonly<StateInterface> => { return this._state; }

    // Emit an event. Use this in commands after state changes to notify of specific changes. Use `onEvent` to subscribe to events.
    protected emitEvent: EventBus<EventTypeMap>["emit"];

    // Use these in commands to update state. Remember to create new objects for any changed state (React's compare-by-reference applies).
    protected setState = (newState: StateInterface) => {
        if(newState === this._state) {
            console.warn(`${this._state.name}.(set|update)State called with same reference! React will likely ignore this call.`);
        }
        this._state = newState;
        this.notifyStateChange();
    }

    // Use these in commands to update state based on previous state. Remember to create new objects for any changed state (React's compare-by-reference applies).
    protected updateState = (stateUpdateFn: (oldState: StateInterface) => StateInterface) => {
        this.setState(stateUpdateFn(this._state));
    }

    // Call this in a static initializer in the final subclass to add the store to the global AppState. 
    // This is necessary for components to be able to find the store when they call `useDataStoreValue`.
    protected static initialize<K extends keyof IAppState>(store: IAppState[K]) {
        globalThis.AppState ??= {} as IAppState;
        AppState[store._state.name as K] ??= store;
    }

    // Helper to notify react components of a state change.
    private notifyStateChange = () => {
        this._listeners.forEach(L => L());
    }

    private _state: StateInterface;
    private _bus = new EventBus<EventTypeMap>();
    private _listeners = new Set<DataStoreListener>();
}

// Helper type to derive the 'state' type from the IAppState keys.
export type StateInterfaceType<StoreKey extends keyof IAppState> = ReturnType<IAppState[StoreKey]['getState']>;

// Helper to use a data store value.
export function useDataStoreValue<StoreKey extends keyof IAppState, DataType>(key: StoreKey, selectorFn: (state: StateInterfaceType<StoreKey>) => DataType) {
    if(!AppState[key]) throw new Error(`Can't call useDataStoreValue with store ${key} because it doesn't exist yet!`);
    return useSyncExternalStore(AppState[key].subscribe, () => selectorFn(AppState[key].getState() as StateInterfaceType<StoreKey>))
}

declare global {
    interface IAppState {}

    var AppState: IAppState;
}