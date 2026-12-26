import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { ConfirmProvider } from '../../components/use-confirm'
import type { History } from '../../types/history'

// Mock the data hooks (mirrors how App.test mocks the data layer) so DoneView renders under
// jsdom with no Supabase. Each test overrides the per-hook return below.
const historyMock = vi.fn()
const tasksMock = vi.fn()
const restoreMutate = vi.fn()
const deleteEntryMutate = vi.fn()

vi.mock('./use-history', () => ({
  useHistory: () => historyMock(),
  useRestoreTask: () => ({ mutate: restoreMutate, isPending: false }),
  useDeleteHistoryEntry: () => ({ mutate: deleteEntryMutate, isPending: false }),
}))
vi.mock('../schedule/use-user-schedule', () => ({
  useUserSchedule: () => ({ data: { timezone: 'America/New_York' } }),
}))
vi.mock('../tasks/use-tasks', () => ({
  useTasks: () => tasksMock(),
}))

import { DoneView } from './DoneView'

// DoneView calls useConfirm() on every render, so it must be wrapped in a ConfirmProvider.
function renderView() {
  return render(
    <ConfirmProvider>
      <DoneView />
    </ConfirmProvider>,
  )
}

function entry(over: Partial<History> = {}): History {
  return {
    id: 'h1',
    user_id: 'u1',
    task_id: 't1',
    text: 'Ship PR6',
    bucket: 'oneoff',
    completed_at: '2026-06-23T16:18:00.000Z',
    created_at: '2026-06-23T16:18:00.000Z',
    ...over,
  }
}

beforeEach(() => {
  vi.clearAllMocks()
  // The default entry's task (t1) is live, so Restore is offered. Tests that need the task to
  // be gone (soft-deleted) override this with an empty list.
  tasksMock.mockReturnValue({ data: [{ id: 't1', x: 0.75, y: 0.25, due: null, recurring: null }] })
})

describe('DoneView', () => {
  it('shows the empty state when there is no history', () => {
    historyMock.mockReturnValue({ data: [], isLoading: false, isError: false })
    renderView()
    expect(screen.getByText(/Nothing done yet/i)).toBeInTheDocument()
  })

  it('renders a history row with its text', () => {
    historyMock.mockReturnValue({ data: [entry()], isLoading: false, isError: false })
    renderView()
    expect(screen.getByText('Ship PR6')).toBeInTheDocument()
  })

  it('shows the mini-card quadrant label from the live task’s x/y', () => {
    historyMock.mockReturnValue({ data: [entry()], isLoading: false, isError: false })
    renderView()
    // t1 sits at (0.75, 0.25): x>=0.5, y<0.5 → Errands.
    expect(screen.getByText('Errands')).toBeInTheDocument()
  })

  it('restoring returns the task AND drops the record from the list (deletes it on success)', () => {
    historyMock.mockReturnValue({ data: [entry()], isLoading: false, isError: false })
    // Make the restore mock invoke its onSuccess so we can assert the follow-up delete.
    restoreMutate.mockImplementation((_vars: unknown, opts?: { onSuccess?: () => void }) =>
      opts?.onSuccess?.(),
    )
    renderView()
    const restore = screen.getByRole('button', { name: /Restore/i })
    fireEvent.click(restore)
    expect(restoreMutate).toHaveBeenCalledWith(
      { taskId: 't1', timeZone: 'America/New_York' },
      expect.objectContaining({ onSuccess: expect.any(Function) }),
    )
    // On restore success the completion record is removed from the Done list.
    expect(deleteEntryMutate).toHaveBeenCalledWith('h1')
  })

  it('hides Restore when the underlying task has been soft-deleted (absent from live tasks)', () => {
    // set_task_undone can't bring back a soft-deleted task, so Restore would be a silent no-op.
    // Once the task drops out of the live set, the button must not render.
    historyMock.mockReturnValue({ data: [entry()], isLoading: false, isError: false })
    tasksMock.mockReturnValue({ data: [] })
    renderView()
    expect(screen.queryByRole('button', { name: /Restore/i })).not.toBeInTheDocument()
  })

  it('deletes the completion RECORD (not the task) only after confirming in the dialog', async () => {
    historyMock.mockReturnValue({ data: [entry()], isLoading: false, isError: false })
    renderView()
    fireEvent.click(screen.getByRole('button', { name: /Delete "Ship PR6"/i }))
    // The themed confirm dialog appears; deletion fires only after its Delete button is clicked.
    const dialog = await screen.findByRole('dialog')
    fireEvent.click(within(dialog).getByRole('button', { name: /^Delete$/ }))
    await waitFor(() => expect(deleteEntryMutate).toHaveBeenCalledWith('h1'))
  })

  it('offers Delete even when the underlying task is gone (record removal is independent)', () => {
    historyMock.mockReturnValue({
      data: [entry({ task_id: null })],
      isLoading: false,
      isError: false,
    })
    tasksMock.mockReturnValue({ data: [] })
    renderView()
    expect(screen.getByRole('button', { name: /Delete "Ship PR6"/i })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Restore/i })).not.toBeInTheDocument()
  })

  it('edges a gone task’s row with the faint-label token, not a fixed hex (dark mode)', () => {
    historyMock.mockReturnValue({
      data: [entry({ task_id: null })],
      isLoading: false,
      isError: false,
    })
    tasksMock.mockReturnValue({ data: [] })
    renderView()
    const row = screen.getByText('Ship PR6').closest('li') as HTMLElement
    expect(row.style.borderLeftColor).toBe('rgb(var(--c-muted-faint))')
  })

  it('does NOT delete when the confirm dialog is cancelled', async () => {
    historyMock.mockReturnValue({ data: [entry()], isLoading: false, isError: false })
    renderView()
    fireEvent.click(screen.getByRole('button', { name: /Delete "Ship PR6"/i }))
    const dialog = await screen.findByRole('dialog')
    fireEvent.click(within(dialog).getByRole('button', { name: /Cancel/i }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
    expect(deleteEntryMutate).not.toHaveBeenCalled()
  })

  it.each([
    ['was due last week', '2026-06-16', 'was due Jun 16'],
    ['is due today', '2026-06-23', 'was due Jun 23'],
    ['is due in five days', '2026-06-28', 'was due Jun 28'],
  ])('only adds the day, after the time, for a finished task that %s', (_when, due, words) => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.setSystemTime(new Date('2026-06-23T18:00:00.000Z'))
    try {
      // Two rows that differ only in the due date of their task: the words are all that differs.
      const live = { x: 0.75, y: 0.25, recurring: null }
      tasksMock.mockReturnValue({
        data: [
          { ...live, id: 't1', due },
          { ...live, id: 't2', due: null },
        ],
      })
      historyMock.mockReturnValue({
        data: [entry({ text: 'Water plants' }), entry({ id: 'h2', task_id: 't2', text: 'Sweep' })],
        isLoading: false,
        isError: false,
      })
      renderView()
      const row = (name: string) => screen.getByText(name).closest('li') as HTMLElement
      const markup = (name: string) => row(name).outerHTML.replaceAll(name, 'NAME')
      const said = within(row('Water plants')).getByText(words)
      // No colour of its own: it takes the grey of the line, like the time before it.
      expect(said.attributes).toHaveLength(0)
      expect(said.previousElementSibling).toHaveTextContent(/^at /)
      expect(markup('Water plants')).toBe(
        markup('Sweep').replace(/(<span>at [^<]*<\/span>)/, `$1<span>${words}</span>`),
      )
    } finally {
      vi.useRealTimers()
    }
  })

  it('gives the year of a due date only when it is not this year in the saved zone', () => {
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.stubEnv('TZ', 'Asia/Tokyo')
    // Still 2026 in New York, the saved zone; already 2027 on the device.
    vi.setSystemTime(new Date('2027-01-01T02:00:00.000Z'))
    try {
      const live = { x: 0.75, y: 0.25, recurring: null }
      tasksMock.mockReturnValue({
        data: [
          { ...live, id: 't1', due: '2026-12-20' },
          { ...live, id: 't2', due: '2025-12-20' },
        ],
      })
      historyMock.mockReturnValue({
        data: [entry(), entry({ id: 'h2', task_id: 't2' })],
        isLoading: false,
        isError: false,
      })
      renderView()
      expect(screen.getByText('was due Dec 20')).toBeInTheDocument()
      expect(screen.getByText('was due Dec 20, 2025')).toBeInTheDocument()
    } finally {
      vi.useRealTimers()
      vi.unstubAllEnvs()
    }
  })

  it('says nothing about the due date of a recurring chore, which is only a reminder day', () => {
    tasksMock.mockReturnValue({
      data: [{ id: 't1', x: 0.75, y: 0.25, due: '2026-06-16', recurring: { frequencyDays: 7 } }],
    })
    historyMock.mockReturnValue({ data: [entry()], isLoading: false, isError: false })
    renderView()
    expect(screen.getByRole('listitem')).not.toHaveTextContent(/due/i)
  })
})

describe('DoneView when loading fails', () => {
  const refetch = vi.fn()
  const again = () => screen.getByRole('button', { name: 'Load again' })
  const stale = 'Couldn’t refresh your history. This is the list from before.'
  const failed = 'Couldn’t load your history. Try again.'
  function result(over: object) {
    return { isLoading: false, isError: true, isFetching: false, refetch, ...over }
  }

  it('keeps the list, with its heading and buttons, under an announced notice', async () => {
    historyMock.mockReturnValue(result({ data: [entry()] }))
    renderView()
    const notice = screen.getByRole('alert')
    expect(notice).toHaveTextContent(stale)
    expect(notice).toHaveClass('text-accent')
    const heading = screen.getByRole('heading', { level: 3 })
    expect(notice.compareDocumentPosition(heading)).toBe(Node.DOCUMENT_POSITION_FOLLOWING)
    expect(screen.queryByText(failed)).not.toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: /Restore/i }))
    expect(restoreMutate).toHaveBeenCalled()
    fireEvent.click(screen.getByRole('button', { name: /Delete "Ship PR6"/i }))
    const dialog = await screen.findByRole('dialog')
    fireEvent.click(within(dialog).getByRole('button', { name: /^Delete$/ }))
    await waitFor(() => expect(deleteEntryMutate).toHaveBeenCalledWith('h1'))
  })

  it.each([
    ['a reload', [entry()]],
    ['the first load', undefined],
  ])('loads once more from the button after %s failed', (_which, data) => {
    historyMock.mockReturnValue(result({ data }))
    renderView()
    expect(again()).toBeEnabled()
    fireEvent.click(again())
    expect(refetch).toHaveBeenCalledOnce()
  })

  it('shows the same words as before when the very first load fails', () => {
    historyMock.mockReturnValue(result({ data: undefined }))
    renderView()
    expect(screen.getByRole('alert')).toHaveTextContent(failed)
    expect(screen.queryByText(stale)).not.toBeInTheDocument()
    expect(screen.queryByText(/Nothing done yet/)).not.toBeInTheDocument()
  })

  it('cannot be pressed while the list is loading, and goes once it has loaded', () => {
    historyMock.mockReturnValue(result({ data: [entry()], isFetching: true }))
    const view = renderView()
    expect(again()).toBeDisabled()
    historyMock.mockReturnValue(result({ data: [entry()], isError: false }))
    view.rerender(
      <ConfirmProvider>
        <DoneView />
      </ConfirmProvider>,
    )
    expect(screen.queryByRole('button', { name: 'Load again' })).not.toBeInTheDocument()
    expect(screen.queryByRole('alert')).not.toBeInTheDocument()
  })
})

describe('DoneView grouped by day', () => {
  beforeEach(() => {
    // Only the clock is faked. The saved zone is New York (mocked above); the device is put in
    // Tokyo, so anything read from the device's clock comes out wrong.
    vi.useFakeTimers({ toFake: ['Date'] })
    vi.stubEnv('TZ', 'Asia/Tokyo')
    vi.setSystemTime(new Date('2026-06-23T16:00:00.000Z')) // noon on June 23 in New York
  })
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllEnvs()
  })

  function done(id: string, completedAt: string) {
    return entry({ id, text: id, completed_at: completedAt })
  }
  function show(data: History[]) {
    historyMock.mockReturnValue({ data, isLoading: false, isError: false })
    return renderView()
  }
  const headings = () => screen.queryAllByRole('heading', { level: 3 }).map((h) => h.textContent)
  const rowsUnder = (name: string) =>
    within(screen.getByRole('heading', { level: 3, name }).parentElement as HTMLElement)
      .getAllByRole('listitem')
      .map((row) => row.textContent)

  it('puts each task under its day, newest first, with only the time in the row', () => {
    show([
      done('late today', '2026-06-23T15:30:00.000Z'),
      done('early today', '2026-06-23T13:05:00.000Z'),
      done('a day ago', '2026-06-22T20:18:00.000Z'),
      done('last week', '2026-06-21T14:00:00.000Z'),
      done('last year', '2025-12-31T17:00:00.000Z'),
    ])
    expect(headings()).toEqual(['Today', 'Yesterday', 'Sun, Jun 21', 'Wed, Dec 31, 2025'])
    expect(rowsUnder('Today')).toEqual([
      expect.stringContaining('late today'),
      expect.stringContaining('early today'),
    ])
    expect(rowsUnder('Yesterday')).toEqual([expect.stringContaining('a day ago')])
    expect(rowsUnder('Sun, Jun 21')).toEqual([expect.stringContaining('last week')])
    expect(rowsUnder('Wed, Dec 31, 2025')).toEqual([expect.stringContaining('last year')])
    expect(screen.getByText('at 4:18 PM')).toBeInTheDocument()
    for (const row of screen.getAllByRole('listitem')) {
      expect(row).not.toHaveTextContent(/Jun|Dec/)
    }
  })

  it('takes day and time from the saved zone, not the device’s, just before midnight', () => {
    const lateEvening = '2026-06-23T03:50:00.000Z' // 11:50 PM on June 22 in New York
    expect(new Date(lateEvening).getDate()).toBe(23) // the device already reads June 23
    show([done('night owl', lateEvening)])
    expect(headings()).toEqual(['Yesterday'])
    expect(screen.getByText('at 11:50 PM')).toBeInTheDocument()
  })

  it('moves Today to Yesterday when the list stays open past midnight', () => {
    show([done('a', '2026-06-23T15:30:00.000Z')])
    expect(headings()).toEqual(['Today'])
    vi.setSystemTime(new Date('2026-06-24T04:00:30.000Z')) // just past midnight in New York
    fireEvent.focus(window)
    expect(headings()).toEqual(['Yesterday'])
  })

  it('styles a day heading like the small headings among the daily habits', () => {
    show([done('a', '2026-06-23T15:30:00.000Z')])
    expect(screen.getByRole('heading', { level: 2, name: 'Done' })).toBeInTheDocument()
    expect(screen.getByRole('heading', { level: 3, name: 'Today' })).toHaveClass(
      'mb-1.5 text-xs font-medium uppercase tracking-wide text-muted',
    )
  })

  it('drops a day’s heading once its last task has left the list', () => {
    const today = done('a', '2026-06-23T15:30:00.000Z')
    const yesterday = done('b', '2026-06-22T15:30:00.000Z')
    const view = show([today, yesterday])
    historyMock.mockReturnValue({ data: [yesterday], isLoading: false, isError: false })
    view.rerender(
      <ConfirmProvider>
        <DoneView />
      </ConfirmProvider>,
    )
    expect(headings()).toEqual(['Yesterday'])
  })

  it.each([
    ['loading', { isLoading: true, isError: false }, 'Loading…'],
    ['failed', { isLoading: false, isError: true }, 'Couldn’t load your history. Try again.'],
    ['empty', { data: [], isLoading: false, isError: false }, /Nothing done yet/],
  ])('shows no day heading when the list is %s', (_state, result, words) => {
    historyMock.mockReturnValue(result)
    renderView()
    expect(screen.getByText(words)).toBeInTheDocument()
    expect(headings()).toEqual([])
  })
})
