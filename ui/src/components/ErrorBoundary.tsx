import { Component, type ErrorInfo, type ReactNode } from "react";
import { AlertTriangle } from "lucide-react";
import { Button } from "@/components/ui/button";

interface Props {
  children: ReactNode;
  /** Optional label shown in the fallback (e.g. the panel name). */
  label?: string;
}

interface State {
  error: Error | null;
}

/**
 * Catches render-time errors in a subtree so one failing panel/query never
 * blanks the whole app. Shows a recoverable fallback with the message.
 */
export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null };

  static getDerivedStateFromError(error: Error): State {
    return { error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    // eslint-disable-next-line no-console
    console.error("UI error boundary caught:", error, info.componentStack);
  }

  reset = () => this.setState({ error: null });

  render() {
    const { error } = this.state;
    if (!error) return this.props.children;

    return (
      <div className="flex h-full flex-col items-center justify-center gap-3 p-6 text-center">
        <AlertTriangle className="h-8 w-8 text-amber-500" />
        <div className="space-y-1">
          <p className="text-sm font-medium">
            {this.props.label ? `${this.props.label} failed to render` : "Something went wrong"}
          </p>
          <p className="max-w-md text-xs text-muted-foreground break-words">
            {error.message}
          </p>
        </div>
        <Button size="sm" variant="outline" onClick={this.reset}>
          Try again
        </Button>
      </div>
    );
  }
}
