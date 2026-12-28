import { useEffect } from 'react'
import { useNow } from '../../hooks/use-now'
import { countDueToday } from '../../lib/due-today'
import { useDailyState } from '../daily-state/use-daily-state'
import { useTimeZone } from '../schedule/use-time-zone'
import { useTasks } from '../tasks/use-tasks'

const APP_NAME = 'TodoClaw'

// Puts the number of tasks due today in front of the name in the browser tab. Mounted by the
// signed-in shell only, so signing out takes the number away. Renders nothing; it is its own
// component so the clock tick re-renders this and not the whole shell.
export function TabTitle() {
  const timeZone = useTimeZone()
  const { data: tasks } = useTasks()
  const { data: daily } = useDailyState(timeZone)
  const now = useNow()
  const count = countDueToday(tasks ?? [], daily?.done ?? {}, timeZone, now)

  useEffect(() => {
    document.title = count > 0 ? `(${count}) ${APP_NAME}` : APP_NAME
    return () => {
      document.title = APP_NAME
    }
  }, [count])

  return null
}
