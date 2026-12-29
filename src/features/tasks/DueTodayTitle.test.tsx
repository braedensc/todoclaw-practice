import { act, render, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { Task } from '../../types/task'
import { EMPTY_DAILY_STATE } from '../daily-state/use-daily-state'
import { DueTodayTitle } from './DueTodayTitle'

// The real hooks over a seeded query cache: a change to the cache is what a finished write (done,
// restore, add) looks like to every reader once its query has refetched.
vi.mock('../../lib/supabase', () => ({ supabase: {} }))

const TZ = 'America/New_York'
const TODAY = '2026-06-24'

function task(over: Partial<Task> = {}): Task {
  return {
    id: 't1',
    user_id: 'u1',
    text: 'File taxes',
    x: 0.5,
    y: 0.5,
    due: TODAY,
    due_time: null,
    staged: false,
    bucket: 'oneoff',
    recurring: null,
    ongoing: false,
    created_at: '2026-06-01T12:00:00Z',
    deleted_at: null,
    completed_at: null,
    start_date: null,
    ...over,
  }
}

function setup(tasks: Task[]) {
  const client = new QueryClient({
    defaultOptions: { queries: { staleTime: Infinity, retry: false } },
  })
  client.setQueryData(['user_schedule'], { timezone: TZ, config: {} })
  client.setQueryData(['daily_state', TODAY], EMPTY_DAILY_STATE)
  client.setQueryData(['tasks'], tasks)
  const view = render(
    <QueryClientProvider client={client}>
      <DueTodayTitle />
    </QueryClientProvider>,
  )
  return { client, view }
}

const titleIs = (title: string) => waitFor(() => expect(document.title).toBe(title))

describe('DueTodayTitle', () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
    vi.setSystemTime(new Date('2026-06-24T16:00:00Z')) // noon in New York
    document.title = 'TodoClaw'
  })
  afterEach(() => vi.useRealTimers())

  it('puts the number of open tasks due today in front of the name', async () => {
    setup([task(), task({ id: 't2' }), task({ id: 't3' })])
    await titleIs('(3) TodoClaw')
  })

  it('shows the name alone when nothing is due today', async () => {
    setup([task({ due: '2026-06-25' })])
    await titleIs('TodoClaw')
  })

  it('follows when a task is done and when it comes back', async () => {
    const { client } = setup([task(), task({ id: 't2' })])
    await titleIs('(2) TodoClaw')

    // Done writes both the done map and tasks.completed_at; restore clears both.
    act(() => {
      client.setQueryData(['daily_state', TODAY], { ...EMPTY_DAILY_STATE, done: { t1: true } })
      client.setQueryData(
        ['tasks'],
        [task({ completed_at: '2026-06-24T16:00:00Z' }), task({ id: 't2' })],
      )
    })
    await titleIs('(1) TodoClaw')

    act(() => {
      client.setQueryData(['daily_state', TODAY], { ...EMPTY_DAILY_STATE, done: { t1: false } })
      client.setQueryData(['tasks'], [task(), task({ id: 't2' })])
    })
    await titleIs('(2) TodoClaw')
  })

  it('follows when a new task is due today', async () => {
    const { client } = setup([])
    await titleIs('TodoClaw')

    act(() => {
      client.setQueryData(['tasks'], [task()])
    })
    await titleIs('(1) TodoClaw')
  })

  it('drops a timed task once its time passes, with no change to the data', async () => {
    setup([task({ due_time: '12:01:00' })])
    await titleIs('(1) TodoClaw')

    await act(() => vi.advanceTimersByTimeAsync(3 * 60_000))
    await titleIs('TodoClaw')
  })

  it('takes the number away when it unmounts', async () => {
    const { view } = setup([task()])
    await titleIs('(1) TodoClaw')

    view.unmount()
    expect(document.title).toBe('TodoClaw')
  })
})
