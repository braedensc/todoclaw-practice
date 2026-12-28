import { describe, expect, it } from 'vitest'
import { countDueToday } from './due-today'
import type { Task } from '../types/task'

const timeZone = 'America/New_York'
// 2026-12-28 12:00 in New York.
const now = new Date('2026-12-28T17:00:00Z')

function task(patch: Partial<Task> = {}): Task {
  return {
    id: 't1',
    user_id: 'u1',
    text: 'Task',
    x: 0.5,
    y: 0.5,
    due: '2026-12-28',
    due_time: null,
    staged: false,
    recurring: null,
    ongoing: false,
    completed_at: null,
    start_date: null,
    worked_days: null,
    created_at: '2026-12-01T00:00:00Z',
    deleted_at: null,
    ...patch,
  } as Task
}

const count = (patch: Partial<Task>, done: Record<string, boolean> = {}) =>
  countDueToday([task(patch)], done, timeZone, now)

// A weekly chore last done this many days before `now`.
const chore = (daysAgo: number) => ({
  frequencyDays: 7,
  lastDoneAt: new Date(now.getTime() - daysAgo * 86_400_000).toISOString(),
  doneCount: 1,
})

describe('countDueToday', () => {
  it('counts each open task due today, placed or not yet placed', () => {
    const tasks = [task(), task({ id: 't2', staged: true })]
    expect(countDueToday(tasks, {}, timeZone, now)).toBe(2)
  })

  it('leaves out overdue, later and undated tasks', () => {
    expect(count({ due: '2026-12-27' })).toBe(0)
    expect(count({ due: '2026-12-29' })).toBe(0)
    expect(count({ due: null })).toBe(0)
  })

  it('leaves out a task that is done, by either mark', () => {
    expect(count({ completed_at: '2026-12-28T15:00:00Z' })).toBe(0)
    expect(count({}, { t1: true })).toBe(0)
    expect(count({}, { t1: false })).toBe(1)
  })

  it('leaves out a paused task', () => {
    expect(count({ start_date: '2026-12-29' })).toBe(0)
    expect(count({ start_date: '2026-12-28' })).toBe(1)
  })

  it('counts a timed task until its time has passed, when the app calls it overdue', () => {
    expect(count({ due_time: '15:00:00' })).toBe(1)
    expect(count({ due_time: '09:00:00' })).toBe(0)
  })

  it('reads today in the given timezone', () => {
    // 01:00 UTC on the 29th is still the 28th in New York.
    const late = new Date('2026-12-29T01:00:00Z')
    expect(countDueToday([task()], {}, timeZone, late)).toBe(1)
    expect(countDueToday([task()], {}, 'UTC', late)).toBe(0)
  })

  it('counts a chore that reads "due today", not one that is overdue or due later', () => {
    expect(count({ due: null, recurring: chore(7) })).toBe(1)
    expect(count({ due: null, recurring: chore(8) })).toBe(1)
    expect(count({ due: null, recurring: chore(9) })).toBe(0)
    expect(count({ due: null, recurring: chore(6) })).toBe(0)
  })

  it('goes by a chore schedule, not by its reminder date', () => {
    expect(count({ due: '2026-12-28', recurring: chore(1) })).toBe(0)
    const wanted = { ...chore(1), nextDueOn: '2026-12-28' }
    expect(count({ due: null, recurring: wanted })).toBe(1)
  })

  it('leaves out a chore already done today', () => {
    expect(count({ due: null, recurring: { ...chore(0), frequencyDays: 1 } })).toBe(0)
  })

  it('leaves out an ongoing project already worked on today', () => {
    expect(count({ ongoing: true, worked_days: ['2026-12-27'] })).toBe(1)
    expect(count({ ongoing: true, worked_days: ['2026-12-28'] })).toBe(0)
  })
})
