import { lazy } from 'react'

import {
  createBrowserRouter,
  RouterProvider,
  Link,
} from 'react-router-dom'

import AppLayout from './layouts/AppLayout'
import Dashboard from './pages/Dashboard'

const Lectures = lazy(
  () => import('./pages/Lectures'),
)

const LectureDetails = lazy(
  () => import('./pages/LectureDetails'),
)

const StudyGuides = lazy(
  () => import('./pages/StudyGuides'),
)

const MathLab = import.meta.env.DEV
  ? lazy(() => import('./pages/MathLab'))
  : null

function PendingPage({ title }: { title: string }) {
  return (
    <section className="empty-state">
      <h1>{title}</h1>
      <p>This workspace is currently under development.</p>
      <Link to="/">Return to overview</Link>
    </section>
  )
}

const router = createBrowserRouter([
  {
    element: <AppLayout />,

    children: [
      {
        index: true,
        element: <Dashboard />,
      },

      ...(MathLab
        ? [
            {
              path: 'math-lab',
              element: <MathLab />,
            },
          ]
        : []),

      {
        path: 'lectures',
        element: <Lectures />,
      },

      {
        path: 'lectures/:id',
        element: <LectureDetails />,
      },

      {
        path: 'study-guides',
        element: <StudyGuides />,
      },

      {
        path: '*',
        element: <PendingPage title="Page not found" />,
      },
    ],
  },
])

export default function App() {
  return <RouterProvider router={router} />
}
