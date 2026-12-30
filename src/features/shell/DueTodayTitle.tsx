import { useEffect } from 'react'
import { useNow } from '../../hooks/use-now'
import { countDueToday } from '../../lib/due-today'
import { useDailyState } from '../daily-state/use-daily-state'
import { useTimeZone } from '../schedule/use-time-zone'
import { useTasks } from '../tasks/use-tasks'

const APP_NAME = 'TodoClaw'

/**
 * Puts the number of open tasks due today in front of the name in the browser tab. Mounted by the
 * signed-in shell only; unmounting (sign-out) puts the plain name back. A component that draws
 * nothing, so the clock tick below re-renders only this and not the whole shell.
 */
export function DueTodayTitle() {
  const timeZone = useTimeZone()
  const { data: tasks } = useTasks()
  const { data: daily } = useDailyState(timeZone)
  // A tick, so the number also follows the clock: a due time passing, or midnight. Only for the
  // re-render: the count reads the time of this render, because an unticked chore's rewound
  // lastDoneAt reads "due tomorrow" from a moment before the tick-off.
  useNow()
  const count = tasks ? countDueToday(tasks, daily?.done ?? {}, timeZone) : 0

  useEffect(() => {
    document.title = count > 0 ? `(${count}) ${APP_NAME}` : APP_NAME
    return () => {
      document.title = APP_NAME
    }
  }, [count])

  return null
}
