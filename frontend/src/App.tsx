import MathLab from './pages/MathLab'
import StudyGuides from './pages/StudyGuides'

import {
  createBrowserRouter,
  RouterProvider,
  Link,
} from 'react-router-dom'

import AppLayout from './layouts/AppLayout'
import Dashboard from './pages/Dashboard'
import Lectures from './pages/Lectures'
import LectureDetails from './pages/LectureDetails'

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

      ...(import.meta.env.DEV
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
