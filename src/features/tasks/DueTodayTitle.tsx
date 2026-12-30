import { useEffect } from 'react'
import { useNow } from '../../hooks/use-now'
import { countDueToday } from '../../lib/due-today'
import { useDailyState } from '../daily-state/use-daily-state'
import { useTimeZone } from '../schedule/use-time-zone'
import { useTasks } from './use-tasks'

const APP_NAME = 'TodoClaw'

/**
 * Puts the number of tasks due today in front of the browser tab's name. Renders nothing; it is
 * mounted only in the signed-in shell, and unmounting (sign-out) puts the bare name back.
 */
export function DueTodayTitle() {
  const { data: tasks = [] } = useTasks()
  const timeZone = useTimeZone()
  const { data: daily } = useDailyState(timeZone)
  // Re-render once a minute: a due time passes and the day turns without any data changing.
  useNow(60_000)
  const count = countDueToday(tasks, daily?.done ?? {}, timeZone)

  useEffect(() => {
    document.title = count > 0 ? `(${count}) ${APP_NAME}` : APP_NAME
  }, [count])
  useEffect(
    () => () => {
      document.title = APP_NAME
    },
    [],
  )

  return null
}
