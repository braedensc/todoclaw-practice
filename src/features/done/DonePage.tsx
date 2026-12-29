import { useEffect, useRef } from 'react'
import { DoneView } from './DoneView'
import { goBack } from '../../lib/route'

// Done on DESKTOP — a centered modal popup over the still-mounted home screen (BackupsPanel /
// SettingsPanel pattern), NOT a page swap. It stays a real `#/done` route (App keeps home rendered
// behind it), so deep links + the browser Back button still work: the scrim click, the ✕ inside
// DoneView, Escape, and Back all route through `goBack`. Mobile keeps the DoneSheet bottom sheet.
// DoneView supplies the panel card (non-bare), its own "Done" heading, and the ✕ (via onClose) —
// the scrim only dims + centers, so the dialog is named off DoneView's region.
//
// Keyboard: the popup itself takes the focus on open (so the first Tab lands on the ✕), Tab wraps
// inside it, and on close the focus goes back to where it was. While another modal is open on top
// (the delete question), that one has the keys.
export function DonePage() {
  const popupRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const popup = popupRef.current
    if (!popup) return
    const opener = document.activeElement
    popup.focus()

    const onKey = (e: KeyboardEvent) => {
      const modals = document.querySelectorAll('[aria-modal="true"]')
      if (Array.from(modals).some((modal) => modal !== popup)) return
      if (e.key === 'Escape') {
        // A held key repeats: the press that closed the delete question must not close this too.
        if (!e.repeat) goBack()
        return
      }
      if (e.key !== 'Tab') return
      const buttons = popup.querySelectorAll<HTMLElement>('button:not([disabled])')
      const first = buttons[0]
      const last = buttons[buttons.length - 1]
      if (!first || !last) return
      // A deleted row or the closed delete question leaves the focus on the page: pull it back.
      const active = document.activeElement
      const outside = !popup.contains(active)
      if (e.shiftKey && (outside || active === first || active === popup)) {
        e.preventDefault()
        last.focus()
      } else if (!e.shiftKey && (outside || active === last)) {
        e.preventDefault()
        first.focus()
      }
    }

    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('keydown', onKey)
      if (opener instanceof HTMLElement) opener.focus()
    }
  }, [])

  return (
    <div
      ref={popupRef}
      role="dialog"
      aria-modal="true"
      aria-label="Done"
      tabIndex={-1}
      className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-scrim/40 p-4 pt-[calc(3rem_+_env(safe-area-inset-top))] focus:outline-none"
      onClick={goBack}
    >
      <div className="w-full max-w-lg" onClick={(e) => e.stopPropagation()}>
        <DoneView onClose={goBack} />
      </div>
    </div>
  )
}
