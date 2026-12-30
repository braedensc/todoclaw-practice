import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, render } from '@testing-library/react'
import App from './App'

// The browser tab's due-today count, driven through the whole app. Same module stubs as
// App.test.tsx, except that the tasks and the daily state can change between renders.
const mockSession = vi.fn<() => { session: unknown; loading: boolean }>()

vi.mock('./features/auth/use-session', () => ({
  useSession: () => mockSession(),
}))
// useIsOwner now asks the server via react-query (the `admin` whoami action); stub it so the shell
// renders without a QueryClientProvider / network, like the data hooks below. Non-owner by default —
// the owner-only Admin entry isn't under test here.
vi.mock('./features/auth/use-is-owner', () => ({
  useIsOwner: () => false,
}))
vi.mock('./hooks/use-is-mobile', () => ({
  useIsMobile: () => false,
}))
vi.mock('./lib/supabase', () => ({
  supabase: {
    auth: {
      signOut: vi.fn(),
      getSession: vi.fn(),
      onAuthStateChange: vi.fn(),
      updateUser: vi.fn(),
      resetPasswordForEmail: vi.fn(),
    },
  },
}))
// A password-recovery link is captured once at module load (lib/recovery-landing reads the hash
// before auth-js clears it), so tests mutate this shared object rather than the URL.
const { recoveryLandingMock } = vi.hoisted(() => ({
  recoveryLandingMock: { kind: 'none' } as { kind: 'none' | 'recovery' | 'dead-link' },
}))
vi.mock('./lib/recovery-landing', () => ({ recoveryLanding: recoveryLandingMock }))
const data = vi.hoisted(() => ({
  tasks: [] as unknown[],
  done: {} as Record<string, boolean>,
}))
vi.mock('./features/tasks/use-tasks', () => ({
  useAddTask: () => ({ mutate: vi.fn(), isPending: false }),
  // GridView (the default tab) reads/mutates tasks; stub them so the shell renders.
  useTasks: () => ({ data: data.tasks }),
  useUpdateTask: () => ({ mutate: vi.fn() }),
  useSoftDeleteTask: () => ({ mutate: vi.fn() }),
}))
// The ✓ on an ongoing project logs a work session through the log_task_work RPC (an optimistic
// react-query mutation) — stubbed like the rest so the shell renders with no QueryClientProvider.
vi.mock('./features/tasks/use-worked', () => ({
  useLogWork: () => ({ mutate: vi.fn() }),
}))
// GridView's grid mark-done action calls useMarkTaskDone; the Done page/sheet reads useHistory +
// its restore/delete mutations (Done data layer). Stub them all so the shell renders (incl. the
// #/done route) without a QueryClientProvider / network.
vi.mock('./features/done/use-history', () => ({
  useMarkTaskDone: () => ({ mutate: vi.fn() }),
  useHistory: () => ({ data: [], isLoading: false, isError: false }),
  useRestoreTask: () => ({ mutate: vi.fn(), isPending: false }),
  useDeleteHistoryEntry: () => ({ mutate: vi.fn(), isPending: false }),
}))
vi.mock('./features/schedule/use-user-schedule', () => ({
  useEnsureUserSchedule: () => ({ mutate: vi.fn() }),
  // The stored zone is deliberately the HOST's own zone: TimezoneMismatchBanner renders whenever
  // stored ≠ device, and these shell tests must be host-independent — stored == device keeps the
  // banner out of the tree on any machine. (Banner behavior has its own test file.)
  useUserSchedule: () => ({
    data: { timezone: Intl.DateTimeFormat().resolvedOptions().timeZone, config: {} },
  }),
  // Exposes BOTH call shapes: Settings saves via mutate; the setup guide's one-click
  // notifications enabler (use-enable-notifications) awaits mutateAsync.
  useSaveScheduleConfig: () => ({
    mutate: vi.fn(),
    mutateAsync: vi.fn(),
    isPending: false,
    isError: false,
  }),
}))
// The inbox bell/badge + deep-link open effect read messages (useQuery/useMutation). Stub them so
// the shell renders without a QueryClientProvider / network.
vi.mock('./features/notifications/use-messages', () => ({
  useMessages: () => ({ data: [], isLoading: false }),
  useUnreadCount: () => 0,
  useMarkMessageRead: () => ({ mutate: vi.fn() }),
  useOpenMessageChat: () => ({ mutate: vi.fn() }),
}))
vi.mock('./features/daily-state/use-daily-state', () => ({
  useDailyState: () => ({
    data: { done: data.done, done_at: {}, habit_done: {}, subtask_done: {}, plan: null },
  }),
}))
// GridView + ListView + the add sheet read/write task reminders (useQuery/useMutation). Stub so
// the shell renders without a QueryClientProvider / network.
vi.mock('./features/reminders/use-task-reminders', () => ({
  useTaskReminders: () => ({ data: new Map() }),
  useTaskReminderWrites: () => ({ add: vi.fn(), remove: vi.fn(), clear: vi.fn(), toggle: vi.fn() }),
}))
// The plan pill (header on desktop / top pill on mobile) + inline PlanBox are driven by
// usePlanController, which reads the AI status / plan mutation (useQuery/useMutation). Stub it so
// the shell renders without a QueryClientProvider; PlanBox itself is pure. A hoisted mutable object
// keeps the empty-state default every other test relies on, while the re-plan tests below flip in a
// plan (and reset it in a finally) to exercise the persistent "Re-plan my day" pill + confirm gate.
const planCtl = vi.hoisted(() => ({
  value: {
    displayPlan: null as unknown,
    paused: false,
    isPending: false,
    isError: false,
    canGenerate: true,
    generate: vi.fn(),
    clear: vi.fn(),
  },
}))
vi.mock('./features/ai/use-plan-controller', () => ({
  usePlanController: () => planCtl.value,
}))
// The shell instantiates one shared chat controller (useChatController = useAiChat + useAiStatus)
// for the inline BabyClaw reply + the chat popup. useAiStatus uses useQuery, so stub both to keep
// the shell rendering without a QueryClientProvider / network.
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
// Daily habits live off the main page now (a gear-area popup + a compact inline name list).
// The inline list reads the habits/daily-state hooks; stub them so the shell renders without a
// QueryClientProvider / network. With no habits, the inline list renders nothing.
vi.mock('./features/habits/use-habits', () => ({
  useHabits: () => ({ data: [], isLoading: false, isError: false }),
  useAddHabit: () => ({ mutate: vi.fn(), isPending: false }),
  useUpdateHabit: () => ({ mutate: vi.fn(), isPending: false }),
  useSoftDeleteHabit: () => ({ mutate: vi.fn(), isPending: false }),
  useToggleDailyFlag: () => ({ mutate: vi.fn(), isPending: false }),
}))

const today = () =>
  new Intl.DateTimeFormat('en-CA', {
    timeZone: Intl.DateTimeFormat().resolvedOptions().timeZone,
  }).format(new Date())

const task = (id: string, due: string | null) => ({
  id,
  text: id,
  due,
  due_time: null,
  completed_at: null,
  x: 0.5,
  y: 0.5,
  staged: false,
})

const signedIn = { session: { user: { id: 'u1' } }, loading: false }
const signedOut = { session: null, loading: false }

describe('browser tab title', () => {
  beforeEach(() => {
    document.title = 'TodoClaw'
    data.tasks = []
    data.done = {}
    mockSession.mockReturnValue(signedIn)
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('puts the number of open tasks due today in front of the name', () => {
    data.tasks = [task('a', today()), task('b', today()), task('c', today())]
    render(<App />)
    expect(document.title).toBe('(3) TodoClaw')
  })

  it('shows the plain name when nothing is due today', () => {
    data.tasks = [task('a', null)]
    render(<App />)
    expect(document.title).toBe('TodoClaw')
  })

  it('follows a task being done, coming back, and a new one due today', () => {
    data.tasks = [task('a', today())]
    const { rerender } = render(<App />)
    expect(document.title).toBe('(1) TodoClaw')

    data.done = { a: true }
    rerender(<App />)
    expect(document.title).toBe('TodoClaw')

    data.done = {}
    rerender(<App />)
    expect(document.title).toBe('(1) TodoClaw')

    data.tasks = [...data.tasks, task('b', today())]
    rerender(<App />)
    expect(document.title).toBe('(2) TodoClaw')
  })

  it('counts an unticked chore at once, before the clock ticks again', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date(2026, 2, 10, 12, 0, 0))
    const { rerender } = render(<App />)

    vi.advanceTimersByTime(5_000)
    const lastDoneAt = new Date(Date.now() - 7 * 86_400_000).toISOString()
    data.tasks = [{ ...task('a', null), recurring: { frequencyDays: 7, lastDoneAt } }]
    rerender(<App />)
    expect(document.title).toBe('(1) TodoClaw')
  })

  it('drops a task when its due time passes, with nothing else changing', () => {
    vi.useFakeTimers()
    vi.setSystemTime(new Date(2026, 2, 10, 12, 0, 0))
    data.tasks = [{ ...task('a', today()), due_time: '12:01:00' }]
    render(<App />)
    expect(document.title).toBe('(1) TodoClaw')

    act(() => {
      vi.advanceTimersByTime(120_000)
    })
    expect(document.title).toBe('TodoClaw')
  })

  it('takes the number away on sign-out', () => {
    data.tasks = [task('a', today())]
    const { rerender } = render(<App />)
    expect(document.title).toBe('(1) TodoClaw')

    mockSession.mockReturnValue(signedOut)
    rerender(<App />)
    expect(document.title).toBe('TodoClaw')
  })
})
