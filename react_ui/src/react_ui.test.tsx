import { describe, expect, test, vi } from 'vitest'
import { parseMGRSParts, isValidMGRS } from './Helpers/MRGS'
import { EventBus } from './Helpers/EventBus'


type TestEvents = {
    'test-event': {
        type: 'test-event'
        message: string
    }
}


describe('parseMGRSParts', () => {
    test('parses a valid compact MGRS coordinate', () => {
        const result = parseMGRSParts('11SLT8531568940')

        expect(result).not.toBeNull()
        expect(result?.zone).toBe(11)
        expect(result?.band).toBe('S')
        expect(result?.square).toBe('LT')
        expect(result?.e).toBe('85315')
        expect(result?.n).toBe('68940')
        expect(result?.precision).toBe(5)
        expect(result?.normalized).toBe('11SLT8531568940')
    })
})


test('parses a valid spaced MGRS coordinate', () => {
    const result = parseMGRSParts('11SLT 85315 68940')

    expect(result).not.toBeNull()
    expect(result?.normalized).toBe('11SLT8531568940')
    expect(result?.precision).toBe(5)
})


test('returns null for an invalid MGRS coordinate', () => {
    const result = parseMGRSParts('INVALID')

    expect(result).toBeNull()
})


test('recognizes a valid MGRS coordinate', () => {
    expect(isValidMGRS('11SLT8531568940')).toBe(true)
})


test('rejects an invalid MGRS coordinate', () => {
    expect(isValidMGRS('INVALID')).toBe(false)
})


test('normalizes lowercase MGRS input', () => {
    const result = parseMGRSParts('11slt8531568940')

    expect(result).not.toBeNull()
    expect(result?.normalized).toBe('11SLT8531568940')
})


test('event bus delivers emitted data to a listener', () => {
    const eventBus = new EventBus<TestEvents>()
    const listener = vi.fn()

    eventBus.on('test-event', listener)

    const event = {
        type: 'test-event' as const,
        message: 'hello'
    }

    eventBus.emit(event)

    expect(listener).toHaveBeenCalledOnce()
    expect(listener).toHaveBeenCalledWith(event)
})


test('event bus unsubscribe stops future events', () => {
    const eventBus = new EventBus<TestEvents>()
    const listener = vi.fn()

    const unsubscribe = eventBus.on('test-event', listener)

    unsubscribe()

    eventBus.emit({
        type: 'test-event',
        message: 'hello'
    })

    expect(listener).not.toHaveBeenCalled()
})


test('event bus notifies multiple listeners for the same event', () => {
    const eventBus = new EventBus<TestEvents>()

    const listenerOne = vi.fn()
    const listenerTwo = vi.fn()

    eventBus.on('test-event', listenerOne)
    eventBus.on('test-event', listenerTwo)

    const event = {
        type: 'test-event' as const,
        message: 'hello'
    }

    eventBus.emit(event)

    expect(listenerOne).toHaveBeenCalledWith(event)
    expect(listenerTwo).toHaveBeenCalledWith(event)
})


test('event bus unsubscribe only removes that listener', () => {
    const eventBus = new EventBus<TestEvents>()

    const listenerOne = vi.fn()
    const listenerTwo = vi.fn()

    const unsubscribeOne = eventBus.on('test-event', listenerOne)
    eventBus.on('test-event', listenerTwo)

    unsubscribeOne()

    const event = {
        type: 'test-event' as const,
        message: 'hello'
    }

    eventBus.emit(event)

    expect(listenerOne).not.toHaveBeenCalled()
    expect(listenerTwo).toHaveBeenCalledWith(event)
})