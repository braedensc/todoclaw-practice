import { describe, expect, it } from 'vitest'
import { countDueToday } from './due-today'
import type { Task } from '../types/task'

const TZ = 'America/New_York'
const NOW = new Date('2026-03-10T16:00:00Z') // 12:00 local
const TODAY = '2026-03-10'

let nextId = 0
const task = (patch: Partial<Task>): Task =>
  ({ id: `t${nextId++}`, due: null, due_time: null, completed_at: null, ...patch }) as Task

const chore = (lastDoneAt: string, due: string | null = null): Task =>
  task({ due, recurring: { frequencyDays: 7, lastDoneAt } as Task['recurring'] })

const count = (tasks: Task[], done: Record<string, boolean> = {}) =>
  countDueToday(tasks, done, TZ, NOW)

describe('countDueToday', () => {
  it('counts the open tasks due today, with or without a time still to come', () => {
    expect(count([task({ due: TODAY }), task({ due: TODAY, due_time: '18:00' })])).toBe(2)
  })

  it('leaves out other days, no date, and a time that has passed', () => {
    expect(
      count([
        task({ due: '2026-03-09' }),
        task({ due: '2026-03-11' }),
        task({}),
        task({ due: TODAY, due_time: '09:00' }),
      ]),
    ).toBe(0)
  })

  it('leaves out completed, done-today and paused tasks', () => {
    const ticked = task({ due: TODAY })
    expect(
      count(
        [
          task({ due: TODAY, completed_at: NOW.toISOString() }),
          ticked,
          task({ due: TODAY, start_date: '2026-03-11' }),
        ],
        { [ticked.id]: true },
      ),
    ).toBe(0)
  })

  it('counts a repeating chore by its cadence, not by its reminder date', () => {
    expect(count([chore('2026-03-03T12:00:00Z')])).toBe(1) // 7 days ago
    expect(count([chore('2026-03-08T12:00:00Z', TODAY)])).toBe(0) // due in 5 days
    expect(count([chore('2026-02-20T12:00:00Z')])).toBe(0) // overdue
    expect(count([chore('2026-03-10T13:00:00Z', TODAY)])).toBe(0) // done today
  })
})
