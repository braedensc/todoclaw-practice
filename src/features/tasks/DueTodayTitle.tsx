import { useEffect } from 'react'
import { useNow } from '../../hooks/use-now'
import { countDueToday } from '../../lib/due-today'
import { useDailyState } from '../daily-state/use-daily-state'
import { useTimeZone } from '../schedule/use-time-zone'
import { useTasks } from './use-tasks'

// The browser tab's name, as index.html sets it.
const APP_TITLE = 'TodoClaw'

// Puts the number of open tasks due today in front of the tab's name: "(3) TodoClaw". Renders
// nothing. Mounted only beside the signed-in shell, so unmounting (sign-out) takes the number away.
// A component of its own so that its clock tick re-renders this and not the shell.
export function DueTodayTitle() {
  const { data: tasks } = useTasks()
  const timeZone = useTimeZone()
  const { data: daily } = useDailyState(timeZone)
  // Re-renders on a tick, so midnight and a passing due time show with no change to the data.
  useNow()

  const count = countDueToday(tasks ?? [], daily?.done ?? {}, { timeZone })

  useEffect(() => {
    document.title = count > 0 ? `(${count}) ${APP_TITLE}` : APP_TITLE
  }, [count])
  useEffect(
    () => () => {
      document.title = APP_TITLE
    },
    [],
  )

  return null
}
