import { render } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import App from './App'

// The tab title through the real App: the number belongs to the signed-in shell only. The mocks
// are the ones App.test.tsx needs to render the shell with no network.
const mockSession = vi.fn<() => { session: unknown; loading: boolean }>()
vi.mock('./features/auth/use-session', () => ({ useSession: () => mockSession() }))
vi.mock('./features/auth/use-is-owner', () => ({ useIsOwner: () => false }))
vi.mock('./hooks/use-is-mobile', () => ({ useIsMobile: () => false }))
vi.mock('./lib/supabase', () => ({
  supabase: { auth: { signOut: vi.fn(), getSession: vi.fn(), onAuthStateChange: vi.fn() } },
}))
vi.mock('./features/tasks/use-tasks', () => {
  const data = [
    {
      id: 't1',
      text: 'File taxes',
      x: 0.5,
      y: 0.5,
      // Today in the host's zone as 'YYYY-MM-DD' (no import: this factory runs hoisted).
      due: new Intl.DateTimeFormat('en-CA').format(new Date()),
      due_time: null,
      staged: false,
      recurring: null,
      ongoing: false,
      created_at: new Date().toISOString(),
      completed_at: null,
      start_date: null,
    },
  ]
  return {
    useAddTask: () => ({ mutate: vi.fn(), isPending: false }),
    useTasks: () => ({ data }),
    useUpdateTask: () => ({ mutate: vi.fn() }),
    useSoftDeleteTask: () => ({ mutate: vi.fn() }),
  }
})
vi.mock('./features/tasks/use-worked', () => ({ useLogWork: () => ({ mutate: vi.fn() }) }))
vi.mock('./features/done/use-history', () => ({
  useMarkTaskDone: () => ({ mutate: vi.fn() }),
  useHistory: () => ({ data: [], isLoading: false, isError: false }),
  useRestoreTask: () => ({ mutate: vi.fn(), isPending: false }),
  useDeleteHistoryEntry: () => ({ mutate: vi.fn(), isPending: false }),
}))
vi.mock('./features/schedule/use-user-schedule', () => ({
  useEnsureUserSchedule: () => ({ mutate: vi.fn() }),
  useUserSchedule: () => ({
    data: { timezone: Intl.DateTimeFormat().resolvedOptions().timeZone, config: {} },
  }),
  useSaveScheduleConfig: () => ({
    mutate: vi.fn(),
    mutateAsync: vi.fn(),
    isPending: false,
    isError: false,
  }),
}))
vi.mock('./features/notifications/use-messages', () => ({
  useMessages: () => ({ data: [], isLoading: false }),
  useUnreadCount: () => 0,
  useMarkMessageRead: () => ({ mutate: vi.fn() }),
  useOpenMessageChat: () => ({ mutate: vi.fn() }),
}))
vi.mock('./features/daily-state/use-daily-state', () => ({
  useDailyState: () => ({
    data: { done: {}, done_at: {}, habit_done: {}, subtask_done: {}, plan: null },
  }),
}))
vi.mock('./features/reminders/use-task-reminders', () => ({
  useTaskReminders: () => ({ data: new Map() }),
  useTaskReminderWrites: () => ({ add: vi.fn(), remove: vi.fn(), clear: vi.fn(), toggle: vi.fn() }),
}))
vi.mock('./features/ai/use-plan-controller', () => ({
  usePlanController: () => ({
    displayPlan: null,
    paused: false,
    isPending: false,
    isError: false,
    canGenerate: true,
    generate: vi.fn(),
    clear: vi.fn(),
  }),
}))
vi.mock('./features/ai/use-ai-status', () => ({
  useAiStatus: () => ({ data: { paused: false } }),
}))
vi.mock('./features/ai/use-ai-chat', () => ({
  useAiChat: () => ({
    items: [],
    liveItems: [],
    busy: false,
    pending: null,
    error: null,
    sessionId: null,
    send: vi.fn(),
    confirm: vi.fn(),
    deny: vi.fn(),
    seed: vi.fn(),
    openSession: vi.fn(),
    newChat: vi.fn(),
  }),
}))
vi.mock('./features/habits/use-habits', () => ({
  useHabits: () => ({ data: [], isLoading: false, isError: false }),
  useAddHabit: () => ({ mutate: vi.fn(), isPending: false }),
  useUpdateHabit: () => ({ mutate: vi.fn(), isPending: false }),
  useSoftDeleteHabit: () => ({ mutate: vi.fn(), isPending: false }),
  useToggleDailyFlag: () => ({ mutate: vi.fn(), isPending: false }),
}))

describe('App tab title', () => {
  it('carries the number while signed in and loses it on sign-out', () => {
    document.title = 'TodoClaw'
    mockSession.mockReturnValue({ session: { user: { id: 'u1' } }, loading: false })
    const view = render(<App />)
    expect(document.title).toBe('(1) TodoClaw')

    mockSession.mockReturnValue({ session: null, loading: false })
    view.rerender(<App />)
    expect(document.title).toBe('TodoClaw')
  })
})
