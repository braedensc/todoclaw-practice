# done

Done tab + the Done data layer (history table + atomic `daily_state` merge RPCs).

## Files

- `DoneView.tsx` — the Done surface (its own dog-themed header banner + ✕ close live inside the
  parchment card). Presented as a centered popup on desktop (`DonePage`, a scrim + max-w-lg card)
  and a bottom sheet on mobile (`DoneSheet`), both off the `#/done` route. In the popup the
  keyboard starts inside, Tab and Shift+Tab stay inside, Escape closes it and focus then returns to
  where it was, except that the delete question handles the keys while it is open. Renders `useHistory()` newest-first as
  mini grid-cards. The list is grouped by day, and a day is the user's own: the day headings and
  the time in each row follow the time zone saved in their settings. Beside each day heading stands
  the number of completions listed under it (`· 3`, read out as `, 3 tasks`); it is outside the
  heading, so the heading is still the day's name. In a card, the row's left
  accent is the live task's quadrant color (from x/y), plus a recurring indicator when the task has
  one. A task with a due date also says `was due Dec 20` after the time (with the year if it is not
  this year); a recurring chore does not, because its date is only a reminder anchor. **Restore**
  (`↩`) appears for any
  completion whose task is still **live** (`canRestore` = the task is in `useTasks`) and calls
  `useRestoreTask` — it clears today's `done` flag so the task returns to the grid. **Delete**
  (`×`) removes THIS completion **record** from the list (`useDeleteHistoryEntry`) after a
  confirm; the task is untouched. If loading the list again fails, people still see the list from
  before, under a note that says so and a `Load again` button (a failed first load shows its own
  words with the same button).
- `use-history.ts`:
  - `useHistory()` — query `history` ordered `completed_at desc`, key `['history']`.
  - `useMarkTaskDone()` — calls the `set_task_done` RPC (atomic merge of today's
    `done`/`done_at` + the history insert, one transaction); invalidates `['history']` and
    `['daily_state', <today>]`.
  - `useRestoreTask()` — calls the `set_task_undone` RPC; invalidates only
    `['daily_state', <today>]` (restore doesn't touch the history row).
  - `useDeleteHistoryEntry()` — `delete` on `history` by row id (owner-scoped RLS); invalidates
    `['history']`.

## Data model

- **`history`** — denormalized completion log. `text`/`bucket` are snapshots so rows survive a
  task soft-delete; `task_id` (nullable, no FK) drives restore-eligibility + the mini-card
  styling lookup. Owner-scoped SELECT / INSERT / DELETE, no UPDATE (a user may remove their own
  completions, but rows are never edited in place). See ADR-0012 (and its 2026-07-05 update:
  history was originally append-only; `×` now deletes the record).
- **`daily_state` merge RPCs** — `SECURITY INVOKER` plpgsql that does an atomic
  `<map> || jsonb_build_object(key, val)` under the row lock, fixing the jsonb-clobber race.
  `user_id` is always `auth.uid()`, never a param. `set_daily_flag` covers `habit_done` /
  `subtask_done` for the later habits PR (no new migration needed). See ADR-0013.

Recurring tasks never write history (they reset `lastDoneAt` instead), so they never appear
here.
