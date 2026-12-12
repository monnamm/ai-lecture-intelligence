import { Link } from 'react-router-dom'

export default function RouteLoadError() {
  return (
    <section
      className="empty-state route-load-error"
      role="alert"
    >
      <h1>Unable to load this page</h1>

      <p>
        Part of the application could not be loaded.
        You can reload the page or return to your overview.
      </p>

      <p>
        Reloading may discard unsaved changes.
      </p>

      <div className="route-load-error-actions">
        <button
          type="button"
          onClick={() => window.location.reload()}
        >
          Reload page
        </button>

        <Link to="/">
          Return to overview
        </Link>
      </div>
    </section>
  )
}
