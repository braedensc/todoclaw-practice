import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { ConfirmProvider } from '../../components/use-confirm'

// The keyboard in the desktop Done popup. jsdom does not move focus on Tab by itself, so these
// check what the popup adds: where focus lands, where it wraps, and when keys are left alone.

const goBack = vi.fn()
const deleteEntryMutate = vi.fn()

vi.mock('../../lib/route', () => ({ goBack: () => goBack() }))
vi.mock('./use-history', () => ({
  useHistory: () => ({
    data: [
      {
        id: 'h1',
        user_id: 'u1',
        task_id: 't1',
        text: 'Ship PR6',
        bucket: 'oneoff',
        completed_at: '2026-06-23T16:18:00.000Z',
        created_at: '2026-06-23T16:18:00.000Z',
      },
    ],
    isLoading: false,
    isError: false,
  }),
  useRestoreTask: () => ({ mutate: vi.fn(), isPending: false }),
  useDeleteHistoryEntry: () => ({ mutate: deleteEntryMutate, isPending: false }),
}))
vi.mock('../schedule/use-user-schedule', () => ({
  useUserSchedule: () => ({ data: { timezone: 'America/New_York' } }),
}))
vi.mock('../tasks/use-tasks', () => ({
  useTasks: () => ({ data: [{ id: 't1', x: 0.75, y: 0.25, due: null, recurring: null }] }),
}))

import { DonePage } from './DonePage'

function Home({ open }: { open: boolean }) {
  return (
    <ConfirmProvider>
      <button type="button">Done link</button>
      {open && <DonePage />}
    </ConfirmProvider>
  )
}

const popup = () => screen.getByRole('dialog', { name: 'Done' })
const closeButton = () => screen.getByRole('button', { name: 'Close done' })
const lastButton = () => screen.getByRole('button', { name: 'Delete "Ship PR6"' })
const press = (key: string, init: KeyboardEventInit = {}) =>
  fireEvent.keyDown(document.activeElement ?? document.body, { key, ...init })

beforeEach(() => {
  vi.clearAllMocks()
})

describe('DonePage keyboard', () => {
  it('takes the focus when it opens, ahead of Close done in the tab order', () => {
    render(<Home open />)
    expect(popup()).toHaveFocus()
    expect(popup().querySelector('button')).toBe(closeButton())
  })

  it('wraps Tab from the last button to the first, and Shift+Tab back', () => {
    render(<Home open />)
    press('Tab', { shiftKey: true })
    expect(lastButton()).toHaveFocus()
    press('Tab')
    expect(closeButton()).toHaveFocus()
    press('Tab', { shiftKey: true })
    expect(lastButton()).toHaveFocus()
  })

  it('pulls Tab back in when the focus has fallen out of the popup', () => {
    render(<Home open />)
    screen.getByRole('button', { name: 'Done link' }).focus()
    press('Tab')
    expect(closeButton()).toHaveFocus()
  })

  it('closes on Escape, but not on the repeats of a held key', () => {
    render(<Home open />)
    press('Escape', { repeat: true })
    expect(goBack).not.toHaveBeenCalled()
    press('Escape')
    expect(goBack).toHaveBeenCalledTimes(1)
  })

  it('leaves Escape and Tab to the delete question while it is open', async () => {
    render(<Home open />)
    fireEvent.click(lastButton())
    const confirmButton = await screen.findByRole('button', { name: 'Delete' })
    expect(confirmButton).toHaveFocus()
    press('Tab')
    expect(confirmButton).toHaveFocus()
    press('Escape')
    await waitFor(() => expect(screen.queryByRole('button', { name: 'Delete' })).toBeNull())
    expect(goBack).not.toHaveBeenCalled()
    expect(deleteEntryMutate).not.toHaveBeenCalled()
  })

  it('puts the focus back where it was once it has closed', () => {
    const { rerender } = render(<Home open={false} />)
    const link = screen.getByRole('button', { name: 'Done link' })
    link.focus()
    rerender(<Home open />)
    expect(popup()).toHaveFocus()
    rerender(<Home open={false} />)
    expect(link).toHaveFocus()
  })
})
