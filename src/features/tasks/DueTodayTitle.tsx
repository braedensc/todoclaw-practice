import { useEffect } from 'react'
import { useTasks } from './use-tasks'
import { useDailyState } from '../daily-state/use-daily-state'
import { useTimeZone } from '../schedule/use-time-zone'
import { useNow } from '../../hooks/use-now'
import { countDueToday } from '../../lib/due-today'

const APP_NAME = 'TodoClaw'

// Writes "(3) TodoClaw" into the browser tab while three open tasks are due today. Renders nothing,
// so its clock tick re-renders nothing else. Mounted only in the signed-in shell: unmounting (sign
// out) puts the plain name back.
export function DueTodayTitle() {
  const timeZone = useTimeZone()
  const { data: tasks } = useTasks()
  const { data: daily } = useDailyState(timeZone)
  // A new day, a due time passing or a chore's cadence running out changes the count with no change
  // in the data.
  useNow()

  // No number until both are loaded, so a task already ticked today is never counted.
  const count = tasks && daily ? countDueToday(tasks, daily.done, timeZone) : 0

  useEffect(() => {
    document.title = count > 0 ? `(${count}) ${APP_NAME}` : APP_NAME
    return () => {
      document.title = APP_NAME
    }
  }, [count])

  return null
}
