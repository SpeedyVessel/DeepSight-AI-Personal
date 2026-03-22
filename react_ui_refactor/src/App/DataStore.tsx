import { useSyncExternalStore } from "react";
import { EventBus } from "../Helpers";

//potential todo/bug avoidance thing- make a 'DeepReadonly' type modifier that makes all data of a type recursively readonly

export type DataStoreListener = () => void;
export interface StateInterfaceBase {
    name: string;
}

// Base class for external data store that holds state for a specific domain (chat, map, navigation, etc)
// There should only be one instance per domain. The subclass handles exposing it on the global AppData, just make sure it's typed such that
// `AppData[DefaultConstructedStateInterface.name]` is the same type as the subclass.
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
//  - Commands still should only return whether or not the mutation was accepted; it shouldn't return the result of the mutation. This is to avoid 
//      a double-notification for components that need to be aware of exact changes via events and may cause exact changes.
//  - Use `setState` and `updateState` to interact with the state object in subclasses.
//  - You can add getters for individual state fields that other components may be interested in, but make sure the result is immutable (readonly or better).
//  - The StateInterface should only contain data, not functions.
// Dependent components should use the `subscribe` function with `useSyncExternalStore` (or its associate `use` wrapper) for state sync, and
// use events for accurate side effects. Remember to use a selector with `useSyncExternalStore` (or its associate `use` wrapper) to retrieve parts of the
// state as needed for efficient rendering. See existing usages for examples.
export class DataStoreBase<StateInterface extends StateInterfaceBase, EventTypeMap = {}> {
    constructor(DefaultConstructedStateInterface: StateInterface) {
        this._state = DefaultConstructedStateInterface;
        this.onEvent = this._bus.on.bind(this._bus);
        this.offEvent = this._bus.off.bind(this._bus);
        this.emitEvent = this._bus.emit.bind(this._bus);
        AppData ??= {} as unknown as IAppData;
        if(AppData[DefaultConstructedStateInterface.name as keyof IAppData]) {
            console.warn(`DataStore ${DefaultConstructedStateInterface.name} was constructed twice! Data may be lost through overwriting!`);
        }
        
        (AppData[DefaultConstructedStateInterface.name as keyof IAppData] as any) = this; 
    }

    onEvent: EventBus<EventTypeMap>["on"];
    offEvent: EventBus<EventTypeMap>["off"];
    subscribe = (listener: DataStoreListener) => {
        this._listeners.add(listener); 
        return () => this._listeners.delete(listener);
    }
    getState = (): Readonly<StateInterface> => { return this._state; }

    protected emitEvent: EventBus<EventTypeMap>["emit"];
    protected setState = (newState: StateInterface) => {
        if(newState === this._state) {
            console.warn(`${this._state.name}.(set|update)State called with same reference! React will likely ignore this call.`);
        }
        this._state = newState;
        this.notifyStateChange();
    }
    protected updateState = (stateUpdateFn: (oldState: StateInterface) => StateInterface) => {
        this.setState(stateUpdateFn(this._state));
    }

    private notifyStateChange = () => {
        this._listeners.forEach(L => L());
    }

    private _state: StateInterface;
    private _bus = new EventBus<EventTypeMap>();
    private _listeners = new Set<DataStoreListener>();
}

export type StateInterfaceType<StoreKey extends keyof IAppData> = ReturnType<IAppData[StoreKey]['getState']>;

export function useDataStoreValue<StoreKey extends keyof IAppData, DataType>(key: StoreKey, selectorFn: (state: StateInterfaceType<StoreKey>) => DataType) {
    return useSyncExternalStore(AppData[key].subscribe, () => selectorFn(AppData[key].getState() as StateInterfaceType<StoreKey>))
}

declare global {
    interface IAppData {}

    var AppData: IAppData;
}