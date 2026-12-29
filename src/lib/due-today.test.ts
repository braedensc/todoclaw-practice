import { describe, expect, it } from 'vitest'
import type { Task } from '../types/task'
import { countDueToday } from './due-today'

const TZ = 'America/New_York'
// Wednesday 2026-06-24, 12:00 in New York.
const NOW = new Date('2026-06-24T16:00:00Z')
const TODAY = '2026-06-24'
const YESTERDAY_NOON = '2026-06-23T16:00:00Z'

function task(over: Partial<Task> = {}): Task {
  return {
    id: 't1',
    user_id: 'u1',
    text: 'File taxes',
    x: 0.5,
    y: 0.5,
    due: TODAY,
    due_time: null,
    staged: false,
    bucket: 'oneoff',
    recurring: null,
    ongoing: false,
    created_at: '2026-06-01T12:00:00Z',
    deleted_at: null,
    completed_at: null,
    start_date: null,
    ...over,
  }
}

const chore = (frequencyDays: number, lastDoneAt: string | null, nextDueOn?: string): Task =>
  task({ due: null, recurring: { frequencyDays, lastDoneAt, doneCount: 1, nextDueOn } })

const count = (tasks: Task[], done: Record<string, boolean> = {}, now = NOW) =>
  countDueToday(tasks, done, { timeZone: TZ, now })

describe('countDueToday', () => {
  it('counts every open task due today, placed or still staged', () => {
    expect(count([task(), task({ id: 't2', staged: true, x: null, y: null })])).toBe(2)
  })

  it('leaves out tasks that are overdue, due later or without a due date', () => {
    expect(
      count([task({ due: '2026-06-23' }), task({ due: '2026-06-25' }), task({ due: null })]),
    ).toBe(0)
  })

  it('counts a timed task until its time has passed, then leaves it out as overdue', () => {
    expect(count([task({ due_time: '18:00:00' })])).toBe(1) // hours ahead
    expect(count([task({ due_time: '13:00:00' })])).toBe(1) // inside the final two hours
    expect(count([task({ due_time: '11:00:00' })])).toBe(0)
  })

  it('leaves out a completed task and one in today’s done map', () => {
    expect(count([task({ completed_at: '2026-06-24T13:00:00Z' })])).toBe(0)
    expect(count([task()], { t1: true })).toBe(0)
    expect(count([task()], { t1: false })).toBe(1)
  })

  it('leaves out a paused task', () => {
    expect(count([task({ start_date: '2026-06-25' })])).toBe(0)
  })

  it('counts a repeating chore that reads "due today"', () => {
    // Daily chore done yesterday noon: 0 days left.
    expect(count([chore(1, YESTERDAY_NOON)])).toBe(1)
    // Two days ago: -1 days left, which the app still labels "due today".
    expect(count([chore(1, '2026-06-22T16:00:00Z')])).toBe(1)
    // Scheduled for today by hand.
    expect(count([chore(30, YESTERDAY_NOON, TODAY)])).toBe(1)
  })

  it('leaves out a chore that is overdue, never done, due later or done today', () => {
    expect(count([chore(1, '2026-06-21T16:00:00Z')])).toBe(0)
    expect(count([chore(7, null)])).toBe(0)
    expect(count([chore(2, YESTERDAY_NOON)])).toBe(0)
    expect(count([chore(1, '2026-06-24T13:00:00Z', TODAY)])).toBe(0)
  })

  it('decides "today" by the user’s timezone, not by UTC', () => {
    // 22:00 on the 24th in New York, already the 25th in UTC.
    expect(count([task()], {}, new Date('2026-06-25T02:00:00Z'))).toBe(1)
  })
})
