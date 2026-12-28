import { urgencyTier } from './visual-urgency'
import { minutesUntilDueTime } from './dates'
import { daysUntil } from './scoring'
import { recurringDoneToday, recurringStatus } from './recurring'
import { isDormant } from './start-date'
import { workRecency } from './worked'
import type { Task } from '../types/task'

/**
 * How many tasks are due today and still open, by the same rules the board shows them: a timed
 * task whose time has passed reads as overdue, a paused task sits out, and a chore goes by its
 * schedule (`due` on a chore is only the reminder anchor).
 */
export function countDueToday(
  tasks: Task[],
  doneMap: Record<string, boolean>,
  timeZone: string,
  now: Date = new Date(),
): number {
  return tasks.filter((task) => {
    if (task.completed_at || doneMap[task.id]) return false
    if (isDormant(task, timeZone, now)) return false

    const chore = recurringStatus(task.recurring, { timeZone, now })
    if (chore) {
      if (recurringDoneToday(task.recurring, timeZone, now)) return false
      // 'due' also covers tomorrow (daysLeft 1); at 0 and -1 the app says "due today".
      return chore.code === 'due' && chore.daysLeft <= 0
    }

    if (workRecency(task, timeZone, now)?.workedToday) return false
    const tier = urgencyTier(
      daysUntil(task.due, { timeZone, now }),
      minutesUntilDueTime(task.due, task.due_time, timeZone, now),
    )
    return tier === 'today' || tier === 'final-hours'
  }).length
}
