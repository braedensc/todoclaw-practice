import { minutesUntilDueTime } from './dates'
import { recurringDoneToday, recurringStatus } from './recurring'
import { daysUntil } from './scoring'
import { isDormant } from './start-date'
import { urgencyTier } from './visual-urgency'
import type { Task } from '../types/task'

/**
 * How many tasks are due today and still open (the number in the browser tab).
 *
 * Completed, done-today and paused tasks don't count. A one-off counts by its due date, until its
 * due time passes (the app calls it overdue from then on). A repeating chore counts by its cadence
 * status, never by `due`, which is only its reminder anchor.
 */
export function countDueToday(
  tasks: Task[],
  doneToday: Record<string, boolean>,
  timeZone: string,
  now: Date = new Date(),
): number {
  return tasks.filter((t) => {
    if (t.completed_at || doneToday[t.id] || isDormant(t, timeZone, now)) return false
    const chore = recurringStatus(t.recurring, { timeZone, now })
    if (chore) {
      if (recurringDoneToday(t.recurring, timeZone, now)) return false
      return chore.code === 'due' && chore.daysLeft <= 0
    }
    const tier = urgencyTier(
      daysUntil(t.due, { timeZone, now }),
      minutesUntilDueTime(t.due, t.due_time, timeZone, now),
    )
    return tier === 'today' || tier === 'final-hours'
  }).length
}
