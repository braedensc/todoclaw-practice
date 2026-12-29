// How many tasks are due today and still open. The browser tab's title shows the number.

import { recurringDoneToday, recurringStatus } from './recurring'
import { daysUntil } from './scoring'
import { isDormant } from './start-date'
import type { Task } from '../types/task'

/**
 * Open tasks due on the user's local day. "Open" leaves out completed tasks, today's done map,
 * chores done today and paused tasks. Overdue ones are not counted.
 *
 * A recurring chore is due by its cadence (or `nextDueOn`), never by `due`, which only anchors its
 * reminder. `daysLeft` 0 and -1 are the two values the app words as "due today".
 */
export function countDueToday(
  tasks: Task[],
  doneToday: Record<string, boolean>,
  timeZone: string,
  now: Date = new Date(),
): number {
  return tasks.filter((task) => {
    if (task.completed_at || doneToday[task.id]) return false
    if (isDormant(task, timeZone, now)) return false
    if (recurringDoneToday(task.recurring, timeZone, now)) return false
    const chore = recurringStatus(task.recurring, { timeZone, now })
    if (chore) return chore.daysLeft === 0 || chore.daysLeft === -1
    return daysUntil(task.due, { timeZone, now }) === 0
  }).length
}
