import { Suspense, useEffect, useState } from 'react'
import {
  NavLink,
  Outlet,
  useLocation,
} from 'react-router-dom'

import ErrorBoundary from '../components/ui/ErrorBoundary'
import RouteLoadError from '../components/ui/RouteLoadError'
import {
  GraduationCap,
  LayoutDashboard,
  Library,
  BookOpen,
  MessageSquare,
  Layers,
} from 'lucide-react'
import { checkBackendHealth } from '../services/health'

const navigation = [
  { label: 'Overview', path: '/', icon: LayoutDashboard },
  { label: 'My lectures', path: '/lectures', icon: Library },
  { label: 'Study guides', path: '/study-guides', icon: BookOpen },
]

export default function AppLayout() {
  const location = useLocation()

  const [health, setHealth] = useState<
    'checking' | 'connected' | 'offline'
  >('checking')

  useEffect(() => {
    const controller = new AbortController()

    checkBackendHealth(controller.signal)
      .then(() => setHealth('connected'))
      .catch(() => {
        if (!controller.signal.aborted) {
          setHealth('offline')
        }
      })

    return () => controller.abort()
  }, [])

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-icon">
            <GraduationCap size={25} />
          </div>
          <div>
            <strong>Lecture</strong>
            <span>Intelligence</span>
          </div>
        </div>

        <div className="nav-label">WORKSPACE</div>

        <nav className="navigation">
          {navigation.map(({ label, path, icon: Icon }) => (
            <NavLink
              key={path}
              to={path}
              end={path === '/'}
              className={({ isActive }) =>
                `nav-item ${isActive ? 'active' : ''}`
              }
            >
              <Icon size={19} />
              <span>{label}</span>
            </NavLink>
          ))}

          <div className="nav-item disabled">
            <MessageSquare size={19} />
            <span>AI assistant</span>
            <small>Soon</small>
          </div>

          <div className="nav-item disabled">
            <Layers size={19} />
            <span>Flashcards</span>
            <small>Soon</small>
          </div>
        </nav>

        <div className="sidebar-footer">
          <div className="avatar">S</div>
          <div>
            <strong>My workspace</strong>
            <span>Local environment</span>
          </div>
        </div>
      </aside>

      <div className="main-area">
        <header className="topbar">
          <span>Academic workspace</span>
          <div className={`health-status ${health}`} role="status">
            <span className="status-dot" />
            {health === 'connected'
              ? 'Backend connected'
              : health === 'checking'
                ? 'Checking connection'
                : 'Backend offline'}
          </div>
        </header>

        <main className="page-content">
          <ErrorBoundary
            key={location.pathname}
            fallback={<RouteLoadError />}
          >
            <Suspense
              fallback={
                <section
                  className="empty-state"
                  role="status"
                  aria-live="polite"
                >
                  <h1>Loading page...</h1>
                  <p>Preparing your workspace.</p>
                </section>
              }
            >
              <Outlet />
            </Suspense>
          </ErrorBoundary>
        </main>
      </div>
    </div>
  )
}
