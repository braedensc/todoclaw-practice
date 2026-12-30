// How many tasks are due today and still open — the number in the browser tab.

import type { Task } from '../types/task'
import { minutesUntilDueTime } from './dates'
import { recurringDoneToday, recurringStatus } from './recurring'
import { daysUntil } from './scoring'
import { isDormant } from './start-date'
import { urgencyTier } from './visual-urgency'

/**
 * Open tasks due today, in the user's `timeZone`. "Due today" is what the cards say:
 * - a task with a due time counts until that time, then it reads overdue and drops out;
 * - a recurring chore goes by its cadence (its `due` is only the reminder anchor);
 * - done, deleted and paused tasks never count.
 */
export function countDueToday(
  tasks: Task[],
  doneToday: Record<string, boolean>,
  timeZone: string,
  now: Date = new Date(),
): number {
  return tasks.filter((t) => {
    if (t.completed_at || t.deleted_at || doneToday[t.id]) return false
    if (isDormant(t, timeZone, now)) return false
    if (t.recurring) {
      if (recurringDoneToday(t.recurring, timeZone, now)) return false
      const status = recurringStatus(t.recurring, { timeZone, now })
      // code 'due' with no days left is what the chore's badge calls "due today".
      return status?.code === 'due' && status.daysLeft <= 0
    }
    const tier = urgencyTier(
      daysUntil(t.due, { timeZone, now }),
      minutesUntilDueTime(t.due, t.due_time, timeZone, now),
    )
    return tier === 'today' || tier === 'final-hours'
  }).length
}
