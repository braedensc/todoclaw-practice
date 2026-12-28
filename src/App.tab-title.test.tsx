import { beforeEach, describe, expect, it, vi } from 'vitest'
import { act, render, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import App from './App'
import { localDateInTZ } from './lib/dates'

// The browser tab's title, through the real app and its real data hooks. Only Supabase is faked:
// every table reads from `db`, and the session from `auth`.
const { db, auth } = vi.hoisted(() => ({
  db: { tasks: [] as Record<string, unknown>[], done: {} as Record<string, boolean> },
  auth: {
    session: null as unknown,
    listeners: new Set<(event: string, session: unknown) => void>(),
  },
}))

vi.mock('./lib/supabase', () => {
  const rows = (table: string) => (table === 'tasks' ? db.tasks : [])
  const one = (table: string) =>
    table === 'daily_state'
      ? {
          user_id: 'u1',
          date: '2000-01-01',
          done: db.done,
          done_at: {},
          plan: null,
          habit_done: {},
          subtask_done: {},
        }
      : null
  // A query builder that accepts any chain of filters.
  const query = (table: string) => {
    let single = false
    const builder: object = new Proxy(
      {},
      {
        get(_target, name) {
          if (name === 'then') {
            return (resolve: (value: unknown) => void) =>
              resolve({ data: single ? one(table) : [...rows(table)], error: null, count: 0 })
          }
          if (name === 'single' || name === 'maybeSingle') {
            return () => {
              single = true
              return builder
            }
          }
          return () => builder
        },
      },
    )
    return builder
  }
  return {
    supabase: {
      from: query,
      rpc: vi.fn(async () => ({ data: null, error: null })),
      functions: { invoke: vi.fn(async () => ({ data: null, error: null })) },
      auth: {
        getSession: async () => ({ data: { session: auth.session } }),
        getUser: async () => ({ data: { user: null }, error: null }),
        onAuthStateChange: (listener: (event: string, session: unknown) => void) => {
          auth.listeners.add(listener)
          return { data: { subscription: { unsubscribe: () => auth.listeners.delete(listener) } } }
        },
        signOut: vi.fn(),
      },
    },
  }
})

const today = localDateInTZ(Intl.DateTimeFormat().resolvedOptions().timeZone)

function task(id: string, patch: Record<string, unknown> = {}) {
  return {
    id,
    user_id: 'u1',
    text: `Task ${id}`,
    x: 0.5,
    y: 0.5,
    due: today,
    due_time: null,
    staged: false,
    bucket: null,
    recurring: null,
    ongoing: false,
    completed_at: null,
    start_date: null,
    worked_days: [],
    created_at: '2026-01-01T00:00:00Z',
    updated_at: '2026-01-01T00:00:00Z',
    deleted_at: null,
    ...patch,
  }
}

function renderApp() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <App />
    </QueryClientProvider>,
  )
  // What every write in the app ends with: the queries it touched are read again.
  return () => act(() => client.invalidateQueries())
}

describe('browser tab title', () => {
  beforeEach(() => {
    db.tasks = []
    db.done = {}
    auth.session = { user: { id: 'u1' } }
    document.title = 'TodoClaw'
  })

  it('says how many open tasks are due today, in front of the name', async () => {
    db.tasks = [task('a'), task('b'), task('c'), task('later', { due: '2999-01-01' })]
    renderApp()
    await waitFor(() => expect(document.title).toBe('(3) TodoClaw'))
  })

  it('says only the name with nothing due today', async () => {
    db.tasks = [task('later', { due: '2999-01-01' })]
    document.title = 'something else'
    const refetch = renderApp()
    await refetch()
    expect(document.title).toBe('TodoClaw')
  })

  it('follows a task being done, coming back, and a new one', async () => {
    db.tasks = [task('a')]
    const refetch = renderApp()
    await waitFor(() => expect(document.title).toBe('(1) TodoClaw'))

    db.tasks = [task('a', { completed_at: new Date().toISOString() })]
    db.done = { a: true }
    await refetch()
    await waitFor(() => expect(document.title).toBe('TodoClaw'))

    db.tasks = [task('a')]
    db.done = { a: false }
    await refetch()
    await waitFor(() => expect(document.title).toBe('(1) TodoClaw'))

    db.tasks = [task('a'), task('b')]
    await refetch()
    await waitFor(() => expect(document.title).toBe('(2) TodoClaw'))
  })

  it('drops the number on sign-out', async () => {
    db.tasks = [task('a')]
    renderApp()
    await waitFor(() => expect(document.title).toBe('(1) TodoClaw'))

    act(() => auth.listeners.forEach((listener) => listener('SIGNED_OUT', null)))
    expect(document.title).toBe('TodoClaw')
  })
})
