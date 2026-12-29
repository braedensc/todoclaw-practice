import { describe, expect, it } from 'vitest'
import { countDueToday } from './due-today'
import type { Task } from '../types/task'

const timeZone = 'America/New_York'
// 2026-03-10, late evening in New York and already 2026-03-11 in UTC.
const now = new Date('2026-03-11T02:00:00Z')
const TODAY = '2026-03-10'

const task = (patch: Partial<Task> = {}): Task =>
  ({
    id: 't1',
    due: TODAY,
    completed_at: null,
    start_date: null,
    recurring: null,
    ...patch,
  }) as Task

const count = (patch: Partial<Task> = {}, done: Record<string, boolean> = {}) =>
  countDueToday([task(patch)], done, timeZone, now)

const chore = (patch: Partial<NonNullable<Task['recurring']>>) => ({
  frequencyDays: 7,
  lastDoneAt: '2026-03-03T01:00:00Z',
  doneCount: 1,
  ...patch,
})

describe('countDueToday', () => {
  it("counts every open task due on the user's local day", () => {
    const tasks = [task({ id: 'a' }), task({ id: 'b', staged: true }), task({ id: 'c' })]
    expect(countDueToday(tasks, {}, timeZone, now)).toBe(3)
  })

  it('leaves out overdue, later and undated tasks', () => {
    expect(count({ due: '2026-03-09' })).toBe(0)
    expect(count({ due: '2026-03-11' })).toBe(0)
    expect(count({ due: null })).toBe(0)
  })

  it('leaves out completed tasks, tasks ticked today and paused tasks', () => {
    expect(count({ completed_at: '2026-03-10T15:00:00Z' })).toBe(0)
    expect(count({}, { t1: true })).toBe(0)
    expect(count({ start_date: '2026-03-11' })).toBe(0)
    expect(count({ start_date: TODAY })).toBe(1)
  })

  it('leaves out a task whose due time has passed, and keeps one still to come', () => {
    // `now` is 22:00 on the user's clock.
    expect(count({ due_time: '21:59:00' })).toBe(0)
    expect(count({ due_time: '22:00:00' })).toBe(1)
    expect(count({ due_time: '23:00:00' })).toBe(1)
  })

  it('counts a recurring chore by its cadence, not by its reminder date', () => {
    expect(count({ due: null, recurring: chore({}) })).toBe(1)
    expect(count({ recurring: chore({ lastDoneAt: '2026-03-08T12:00:00Z' }) })).toBe(0)
  })

  it('counts a chore scheduled for today', () => {
    expect(count({ due: null, recurring: chore({ nextDueOn: TODAY }) })).toBe(1)
  })

  it('leaves out an overdue chore and one done today', () => {
    expect(count({ recurring: chore({ lastDoneAt: '2026-02-01T12:00:00Z' }) })).toBe(0)
    expect(count({ recurring: chore({ lastDoneAt: null }) })).toBe(0)
    expect(
      count({ recurring: chore({ frequencyDays: 1, lastDoneAt: '2026-03-10T12:00:00Z' }) }),
    ).toBe(0)
  })
})
