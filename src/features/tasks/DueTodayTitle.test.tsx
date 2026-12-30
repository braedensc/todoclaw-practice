import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, render, renderHook, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import App from '../../App'
import { ToastProvider } from '../../components/use-toast'
import { localDateInTZ } from '../../lib/dates'
import { useMarkTaskDone, useRestoreTask } from '../done/use-history'
import { useAddTask } from './use-tasks'

// The browser tab's "due today" number, through the real app: the real task and daily-state
// queries and the real add / done / restore mutations, over a small in-memory backend.
const backend = vi.hoisted(() => ({
  tasks: [] as Record<string, unknown>[],
  done: {} as Record<string, boolean>,
}))
const mockSession = vi.hoisted(() => vi.fn<() => { session: unknown; loading: boolean }>())

vi.mock('../auth/use-session', () => ({ useSession: () => mockSession() }))

vi.mock('../../lib/supabase', () => {
  type Args = Record<string, unknown>
  const query = (table: string) => {
    let one = false
    let inserted: Args | null = null
    const answer = () => {
      if (inserted) return inserted
      if (table === 'tasks') return backend.tasks.map((t) => ({ ...t }))
      if (table === 'daily_state') {
        const date = new Intl.DateTimeFormat('en-CA').format(new Date())
        const maps = { done_at: {}, habit_done: {}, subtask_done: {}, plan: null }
        return { user_id: 'u1', date, done: { ...backend.done }, ...maps }
      }
      return one ? null : []
    }
    const chain: unknown = new Proxy(
      {},
      {
        get(_, method: string) {
          if (method === 'then') {
            return (ok: (v: unknown) => unknown, no: (e: unknown) => unknown) =>
              Promise.resolve({ data: answer(), error: null }).then(ok, no)
          }
          return (arg: Args) => {
            if (method === 'maybeSingle' || method === 'single') one = true
            if (method === 'insert' && table === 'tasks') {
              inserted = row(`added-${backend.tasks.length}`, arg)
              backend.tasks.push(inserted)
            }
            return chain
          }
        },
      },
    )
    return chain
  }
  const row = (id: string, fields: Args) => ({
    id,
    user_id: 'u1',
    text: id,
    x: 0.5,
    y: 0.5,
    due: null,
    due_time: null,
    staged: false,
    bucket: null,
    recurring: null,
    ongoing: false,
    created_at: new Date().toISOString(),
    deleted_at: null,
    completed_at: null,
    start_date: null,
    ...fields,
  })
  return {
    supabase: {
      from: query,
      rpc: async (name: string, args: { p_task_id?: string }) => {
        const task = backend.tasks.find((t) => t.id === args?.p_task_id)
        if (task && (name === 'set_task_done' || name === 'set_task_undone')) {
          const done = name === 'set_task_done'
          task.completed_at = done ? new Date().toISOString() : null
          backend.done[task.id as string] = done
        }
        return { data: null, error: null }
      },
      functions: { invoke: async () => ({ data: null, error: null }) },
      auth: { signOut: vi.fn(), getUser: async () => ({ data: { user: null } }) },
    },
  }
})

const timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone
const today = () => localDateInTZ(timeZone)
const dueTask = (id: string) => ({
  id,
  user_id: 'u1',
  text: id,
  x: 0.5,
  y: 0.5,
  due: today(),
  due_time: null,
  staged: false,
  bucket: null,
  recurring: null,
  created_at: new Date().toISOString(),
  deleted_at: null,
  completed_at: null,
})

const signedIn = { session: { user: { id: 'u1' } }, loading: false }

function renderApp() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={client}>
      <ToastProvider>{children}</ToastProvider>
    </QueryClientProvider>
  )
  const app = () => (
    <QueryClientProvider client={client}>
      <App />
    </QueryClientProvider>
  )
  const view = render(app())
  const actions = renderHook(
    () => ({ done: useMarkTaskDone(), restore: useRestoreTask(), add: useAddTask() }),
    { wrapper },
  ).result
  return { actions, rerender: () => view.rerender(app()) }
}

const titleBecomes = (title: string) => waitFor(() => expect(document.title).toBe(title))

describe('the browser tab title', () => {
  beforeEach(() => {
    document.title = 'TodoClaw'
    backend.tasks = []
    backend.done = {}
    mockSession.mockReturnValue(signedIn)
  })
  afterEach(() => vi.clearAllMocks())

  it('puts the number of open tasks due today in front of the name', async () => {
    backend.tasks = [dueTask('a'), dueTask('b'), dueTask('c')]
    renderApp()
    await titleBecomes('(3) TodoClaw')
  })

  it('shows the name alone when nothing is due today', async () => {
    backend.tasks = [{ ...dueTask('later'), due: '2999-01-01' }]
    renderApp()
    // Wait for the loaded board, so the title is not just the one from before the tasks arrived.
    await screen.findAllByText('later')
    expect(document.title).toBe('TodoClaw')
  })

  it('follows when a task is done, restored, and newly added for today', async () => {
    backend.tasks = [dueTask('a'), dueTask('b')]
    const { actions } = renderApp()
    await titleBecomes('(2) TodoClaw')

    await act(() =>
      actions.current.done.mutateAsync({ taskId: 'a', text: 'a', bucket: null, timeZone }),
    )
    await titleBecomes('(1) TodoClaw')

    await act(() => actions.current.restore.mutateAsync({ taskId: 'a', timeZone }))
    await titleBecomes('(2) TodoClaw')

    await act(() => actions.current.add.mutateAsync({ text: 'new', due: today() }))
    await titleBecomes('(3) TodoClaw')
  })

  it('takes the number away on sign-out', async () => {
    backend.tasks = [dueTask('a')]
    const { rerender } = renderApp()
    await titleBecomes('(1) TodoClaw')

    mockSession.mockReturnValue({ session: null, loading: false })
    rerender()
    await titleBecomes('TodoClaw')
  })
})
