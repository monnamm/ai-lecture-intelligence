import { useEffect, useRef } from 'react'
import { useBlocker } from 'react-router-dom'
import { AlertTriangle } from 'lucide-react'

import '../../styles/navigation-guard.css'

interface Props {
  active: boolean
  hasUnsavedResponse: boolean
}

export default function NavigationGuard({
  active,
  hasUnsavedResponse,
}: Props) {
  const blocker = useBlocker(active)
  const dialogRef = useRef<HTMLDialogElement>(null)

  const blocked = blocker.state === 'blocked'

  useEffect(() => {
    const dialog = dialogRef.current

    if (!dialog) return

    if (blocked && !dialog.open) {
      dialog.showModal()
    } else if (!blocked && dialog.open) {
      dialog.close()
    }
  }, [blocked])

  function stayOnPage() {
    if (blocker.state === 'blocked') {
      blocker.reset()
    }
  }

  function leavePage() {
    if (blocker.state === 'blocked') {
      blocker.proceed()
    }
  }

  return (
    <dialog
      ref={dialogRef}
      className="navigation-guard"
      aria-labelledby="navigation-guard-title"
      aria-describedby="navigation-guard-description"
      onCancel={(event) => {
        event.preventDefault()
        stayOnPage()
      }}
    >
      <div className="ng-icon">
        <AlertTriangle size={26} />
      </div>

      <h2 id="navigation-guard-title">
        {active
          ? 'Leave this page?'
          : 'Processing has ended'}
      </h2>

      <p id="navigation-guard-description">
        {!active
          ? 'There is no active generation or pending save. You can continue or stay on this page to review the result.'
          : hasUnsavedResponse
            ? 'Your generated study guide has not been saved yet. Leaving this page may permanently lose the generated material.'
            : 'Your study guide is currently being processed. Leaving this page may interrupt access to the result, while AI processing may continue on the server.'}
      </p>

      {active && (
        <p className="ng-recommendation">
          We recommend staying on this page until
          your study guide has been saved.
        </p>
      )}

      <div className="ng-actions">
        <button
          type="button"
          className="ng-stay"
          onClick={stayOnPage}
          autoFocus
        >
          Stay on page
        </button>

        <button
          type="button"
          className="ng-leave"
          onClick={leavePage}
        >
          {active ? 'Leave page' : 'Continue'}
        </button>
      </div>
    </dialog>
  )
}
