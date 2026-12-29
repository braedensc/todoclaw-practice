// How many open tasks are due today — the number in the browser tab (DueTodayTitle).
//
// "Due today" means what the screen calls due today: a dated task whose urgency tier is today or
// final-hours (a timed task reads overdue once its time passes), or a repeating chore labelled
// "due today". Overdue work is not counted.

import type { Task } from '../types/task'
import { minutesUntilDueTime } from './dates'
import { recurringDoneToday, recurringStatus } from './recurring'
import { daysUntil } from './scoring'
import { isDormant } from './start-date'
import { urgencyTier } from './visual-urgency'

export function countDueToday(
  tasks: Task[],
  /** Today's daily_state.done map. */
  done: Record<string, boolean>,
  { timeZone, now = new Date() }: { timeZone: string; now?: Date },
): number {
  return tasks.filter((t) => {
    if (t.completed_at || done[t.id] || isDormant(t, timeZone, now)) return false

    if (t.recurring) {
      // A chore is never "completed": today's completion is on recurring.lastDoneAt. Its `due`
      // is only the reminder anchor, so it is not read here.
      if (recurringDoneToday(t.recurring, timeZone, now)) return false
      const status = recurringStatus(t.recurring, { timeZone, now })
      // daysLeft, never the label: 'due' with daysLeft <= 0 is what reads "due today".
      return status?.code === 'due' && status.daysLeft <= 0
    }

    const tier = urgencyTier(
      daysUntil(t.due, { timeZone, now }),
      minutesUntilDueTime(t.due, t.due_time, timeZone, now),
    )
    return tier === 'today' || tier === 'final-hours'
  }).length
}
