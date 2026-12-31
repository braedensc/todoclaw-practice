import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { ConfirmProvider } from '../../components/use-confirm'
import type { History } from '../../types/history'

// The number of finished tasks beside each day heading on Done. The mocked list really loses an
// entry when it is deleted, so what follows from that can be read off the screen.

let entries: History[] = []

vi.mock('./use-history', () => ({
  useHistory: () => ({ data: entries, isLoading: false, isError: false }),
  useRestoreTask: () => ({
    mutate: (_vars: unknown, opts?: { onSuccess?: () => void }) => opts?.onSuccess?.(),
    isPending: false,
  }),
  useDeleteHistoryEntry: () => ({
    mutate: (id: string) => {
      entries = entries.filter((e) => e.id !== id)
    },
    isPending: false,
  }),
}))
vi.mock('../schedule/use-user-schedule', () => ({
  useUserSchedule: () => ({ data: { timezone: 'America/New_York' } }),
}))
vi.mock('../tasks/use-tasks', () => ({
  useTasks: () => ({ data: [{ id: 'live', x: 0.75, y: 0.25, due: null, recurring: null }] }),
}))

import { DonePage } from './DonePage'
import { DoneSheet } from './DoneSheet'
import { DoneView } from './DoneView'

function done(id: string, completedAt: string): History {
  return {
    id,
    user_id: 'u1',
    task_id: 'live',
    text: id,
    bucket: 'oneoff',
    completed_at: completedAt,
    created_at: completedAt,
  }
}

const view = () => (
  <ConfirmProvider>
    <DoneView />
  </ConfirmProvider>
)

/** What stands on each day's line, without the parts that match `leftOut`. */
function dayLines(leftOut: string) {
  return screen.queryAllByRole('heading', { level: 3 }).map((heading) => {
    const line = (heading.parentElement as HTMLElement).cloneNode(true) as HTMLElement
    line.querySelectorAll(`ul, ${leftOut}`).forEach((el) => el.remove())
    return line.textContent
  })
}
const seen = () => dayLines('.sr-only')
const spoken = () => dayLines('[aria-hidden]')

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(new Date('2026-06-23T16:00:00.000Z')) // noon on June 23 in New York
  entries = [
    done('a', '2026-06-23T15:30:00.000Z'),
    done('b', '2026-06-23T14:30:00.000Z'),
    done('c', '2026-06-23T13:30:00.000Z'),
    done('d', '2026-06-22T15:30:00.000Z'),
  ]
})
afterEach(() => {
  vi.useRealTimers()
})

describe('the number beside each day on Done', () => {
  it('shows beside each day how many tasks are listed under it', () => {
    render(view())
    expect(seen()).toEqual(['Today· 3', 'Yesterday· 1'])
    for (const [index, heading] of screen.getAllByRole('heading', { level: 3 }).entries()) {
      const rows = within(heading.parentElement as HTMLElement).getAllByRole('listitem')
      expect(rows).toHaveLength([3, 1][index]!)
    }
  })

  it('says it to a screen reader as words, one task or several', () => {
    render(view())
    expect(spoken()).toEqual(['Today, 3 tasks', 'Yesterday, 1 task'])
  })

  it('follows when a record is removed, and the day goes with its last task', async () => {
    const { rerender } = render(view())
    const remove = async (id: string) => {
      fireEvent.click(screen.getByRole('button', { name: `Delete "${id}"` }))
      const dialog = await screen.findByRole('dialog')
      fireEvent.click(within(dialog).getByRole('button', { name: /^Delete$/ }))
      await waitFor(() => expect(entries.map((e) => e.id)).not.toContain(id))
      rerender(view())
    }
    await remove('a')
    expect(seen()).toEqual(['Today· 2', 'Yesterday· 1'])
    await remove('d')
    expect(seen()).toEqual(['Today· 2'])
  })

  it('follows when a task goes back to the board, and the day goes with its last task', () => {
    const { rerender } = render(view())
    const restore = (id: string) => {
      fireEvent.click(screen.getByRole('button', { name: `Restore "${id}"` }))
      rerender(view())
    }
    restore('b')
    expect(seen()).toEqual(['Today· 2', 'Yesterday· 1'])
    restore('d')
    expect(seen()).toEqual(['Today· 2'])
  })

  it.each([
    ['in the popup on a computer', DonePage],
    ['in the sheet on a phone', DoneSheet],
  ])('is there %s', (_where, Surface) => {
    render(
      <ConfirmProvider>
        <Surface />
      </ConfirmProvider>,
    )
    expect(seen()).toEqual(['Today· 3', 'Yesterday· 1'])
  })
})
