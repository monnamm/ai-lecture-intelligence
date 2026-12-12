import { Component } from 'react'
import type {
  ReactNode,
  ErrorInfo,
} from 'react'

interface Props {
  children: ReactNode
  fallback: ReactNode
}

interface State {
  failed: boolean
}

export default class ErrorBoundary extends Component<
  Props,
  State
> {
  state: State = {
    failed: false,
  }

  static getDerivedStateFromError(): State {
    return {
      failed: true,
    }
  }

  componentDidCatch(
    error: Error,
    info: ErrorInfo,
  ) {
    if (import.meta.env.DEV) {
      console.error(
        'Component rendering failed:',
        error,
        info.componentStack,
      )
    }
  }

  render() {
    if (this.state.failed) {
      return this.props.fallback
    }

    return this.props.children
  }
}
