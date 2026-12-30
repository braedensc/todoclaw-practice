import { describe, expect, it } from 'vitest'
import { countDueToday } from './due-today'
import type { Task } from '../types/task'

const timeZone = 'America/New_York'
// 10:00 on 2026-03-10 in New York.
const now = new Date('2026-03-10T14:00:00Z')

const task = (fields: Partial<Task> = {}): Task => ({
  id: 't',
  user_id: 'u',
  text: 'a task',
  x: 0.5,
  y: 0.5,
  due: '2026-03-10',
  due_time: null,
  staged: false,
  bucket: null,
  recurring: null,
  ongoing: false,
  created_at: '2026-03-01T00:00:00Z',
  deleted_at: null,
  completed_at: null,
  start_date: null,
  ...fields,
})

const count = (t: Task, done: Record<string, boolean> = {}) =>
  countDueToday([t], done, timeZone, now)

const chore = (daysAgo: number, frequencyDays = 7) => ({
  frequencyDays,
  lastDoneAt: new Date(now.getTime() - daysAgo * 86_400_000).toISOString(),
  doneCount: 1,
})

describe('countDueToday', () => {
  it('counts an open task due today, placed or not', () => {
    expect(count(task())).toBe(1)
    expect(count(task({ staged: true }))).toBe(1)
  })

  it('leaves out overdue, later and undated tasks', () => {
    expect(count(task({ due: '2026-03-09' }))).toBe(0)
    expect(count(task({ due: '2026-03-11' }))).toBe(0)
    expect(count(task({ due: null }))).toBe(0)
  })

  it('counts a timed task until its time has passed', () => {
    expect(count(task({ due_time: '17:00:00' }))).toBe(1)
    expect(count(task({ due_time: '11:00:00' }))).toBe(1)
    expect(count(task({ due_time: '09:00:00' }))).toBe(0)
  })

  it('leaves out done, deleted and paused tasks', () => {
    expect(count(task({ completed_at: now.toISOString() }))).toBe(0)
    expect(count(task({ deleted_at: now.toISOString() }))).toBe(0)
    expect(count(task(), { t: true })).toBe(0)
    expect(count(task({ start_date: '2026-03-11' }))).toBe(0)
  })

  it('reads "today" in the given time zone', () => {
    // 2026-03-10T14:00Z is already 2026-03-11 in Kiritimati (UTC+14).
    const due = task({ due: '2026-03-11' })
    expect(countDueToday([due], {}, 'Pacific/Kiritimati', now)).toBe(1)
  })

  it('counts a recurring chore by its cadence, not by its reminder date', () => {
    const c = (recurring: Task['recurring']) => count(task({ due: null, recurring }))
    expect(c(chore(7))).toBe(1) // due today
    expect(c(chore(8))).toBe(1) // one day late still reads "due today" in the app
    expect(c(chore(10))).toBe(0) // overdue
    expect(c(chore(6))).toBe(0) // due tomorrow
    expect(c(chore(0, 1))).toBe(0) // done today
    expect(count(task({ due: '2026-03-10', recurring: chore(1) }))).toBe(0)
  })
})
