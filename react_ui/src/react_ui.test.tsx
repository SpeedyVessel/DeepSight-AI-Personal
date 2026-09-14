import { describe, expect, test, vi } from 'vitest'
import { parseMGRSParts, isValidMGRS } from './Helpers/MRGS'
import { EventBus } from './Helpers/EventBus'


type TestEvents = {
    'test-event': {
        type: 'test-event'
        message: string
    }
}


//MGRS Tests
//These tests verify that the frontend correctly parses, validates, and normalizes MGRS coordinates
//Group related parseMGRSParts tests together
describe('parseMGRSParts', () => {
    //Verify a valid compact MGRS coordinate is split into the correct individual components
    test('parses a valid compact MGRS coordinate', () => {
        //Run MGRS parser
        const result = parseMGRSParts('11SLT8531568940')

        //Confirm the parser returned a result instead of null
        expect(result).not.toBeNull()
        //Verify each part of the coordinate was parsed correctly
        expect(result?.zone).toBe(11)
        expect(result?.band).toBe('S')
        expect(result?.square).toBe('LT')
        expect(result?.e).toBe('85315')
        expect(result?.n).toBe('68940')
        //Verify expected MGRS precision
        expect(result?.precision).toBe(5)
        //Verify the normalized coordinate is correct
        expect(result?.normalized).toBe('11SLT8531568940')
    })
})


//Verify that MGRS input containing spaces is still accepted
test('parses a valid spaced MGRS coordinate', () => {
    //Run parser using a spaced coordinate
    const result = parseMGRSParts('11SLT 85315 68940')

    expect(result).not.toBeNull()
    //Verify spaces were removed during normalization
    expect(result?.normalized).toBe('11SLT8531568940')
    //Verify precision remains correct after normalizaion
    expect(result?.precision).toBe(5)
})


//Verify invalid MGRS text is rejected
test('returns null for an invalid MGRS coordinate', () => {
    const result = parseMGRSParts('INVALID')

    //Invalid input should return null rather than being parsed
    expect(result).toBeNull()
})


//Verify the validation helper reconizes a valid MGRS coordinate
test('recognizes a valid MGRS coordinate', () => {
    expect(isValidMGRS('11SLT8531568940')).toBe(true)
})


//Verify the validation helper rejects invalid input
test('rejects an invalid MGRS coordinate', () => {
    expect(isValidMGRS('INVALID')).toBe(false)
})


//Verify lowercase MGRS input is normalized to uppercase
test('normalizes lowercase MGRS input', () => {
    const result = parseMGRSParts('11slt8531568940')

    //Verify the lowercase coordinate was still accepted
    expect(result).not.toBeNull()
    //Verify the normalized version uses uppercase
    expect(result?.normalized).toBe('11SLT8531568940')
})


//Event Bus Tests
//Tests verify that the frontend EventBus correctly registers listeners, sends events, and removes listeners
//Verify an emitted event is delivered to a registered listener
test('event bus delivers emitted data to a listener', () => {
    //Create a real EventBus instance using the TestEvents type
    const eventBus = new EventBus<TestEvents>()
    //Create a mock listener function
    //vi.fn() records whether it was called and what argumenets it received
    const listener = vi.fn()

    //Register the listener for "test-event"
    eventBus.on('test-event', listener)
    
    //Create the event that will be emitted
    const event = {
        type: 'test-event' as const,
        message: 'hello'
    }

    //Send the event through the EventBus
    eventBus.emit(event)

    //Verify the listener was cakked exectly once
    expect(listener).toHaveBeenCalledOnce()
    //Verify the listener received the correct event data
    expect(listener).toHaveBeenCalledWith(event)
})


//Verify unsubscribing prevents a listener from receiving future events
test('event bus unsubscribe stops future events', () => {
    const eventBus = new EventBus<TestEvents>()
    const listener = vi.fn()

    //Register the listener and save the unsubscribe function returned by EvenBus.on()
    const unsubscribe = eventBus.on('test-event', listener)

    //Remove the listener
    unsubscribe()

    //Emit an event after the listener has been removed
    eventBus.emit({
        type: 'test-event',
        message: 'hello'
    })

    //Verify the removed listener was not called
    expect(listener).not.toHaveBeenCalled()
})


//Verify multiple listeners registered for the same event all receive the emitted event
test('event bus notifies multiple listeners for the same event', () => {
    const eventBus = new EventBus<TestEvents>()

    //Create two separate mock listeners
    const listenerOne = vi.fn()
    const listenerTwo = vi.fn()

    //Register both listeners for the same event
    eventBus.on('test-event', listenerOne)
    eventBus.on('test-event', listenerTwo)

    const event = {
        type: 'test-event' as const,
        message: 'hello'
    }

    //Emit one event
    eventBus.emit(event)

    //Verify both listeners received the same event
    expect(listenerOne).toHaveBeenCalledWith(event)
    expect(listenerTwo).toHaveBeenCalledWith(event)
})


//Verify unsubscribing one listener does not remove other listeners registered for the same event
test('event bus unsubscribe only removes that listener', () => {
    const eventBus = new EventBus<TestEvents>()

    const listenerOne = vi.fn()
    const listenerTwo = vi.fn()

    //Register both listeners and save the unsubscribe function only for listenerOne
    const unsubscribeOne = eventBus.on('test-event', listenerOne)
    eventBus.on('test-event', listenerTwo)

    //Remove only listenerOne
    unsubscribeOne()

    const event = {
        type: 'test-event' as const,
        message: 'hello'
    }

    //Emit the event after removing listenerOne
    eventBus.emit(event)

    //listenerOne should no longer receive events
    expect(listenerOne).not.toHaveBeenCalled()
    //listenerTwo should still receive the event normally
    expect(listenerTwo).toHaveBeenCalledWith(event)
})