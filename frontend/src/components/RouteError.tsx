import { AlertTriangle } from "lucide-react";
import { isRouteErrorResponse, Link, useRouteError } from "react-router";
import { Button } from "@/components/ui/button";

/** Shown instead of the framework's default screen when a page crashes. */
export function RouteError() {
  const error = useRouteError();
  const message = isRouteErrorResponse(error)
    ? `${error.status} ${error.statusText}`
    : error instanceof Error
      ? error.message
      : String(error);
  const stack = error instanceof Error ? error.stack : undefined;

  return (
    <div className="mx-auto max-w-2xl space-y-4 p-8">
      <h1 className="flex items-center gap-2 text-xl font-semibold">
        <AlertTriangle className="h-5 w-5 text-danger" /> Something went wrong on this page
      </h1>
      <p className="text-sm text-muted-foreground">
        Your code and progress are saved on the server. Reloading usually helps.
      </p>
      <div className="flex gap-2">
        <Button onClick={() => window.location.reload()}>Reload page</Button>
        <Link to="/" className="inline-flex h-9 items-center rounded-md border border-border px-4 text-sm hover:bg-muted">
          Back to course
        </Link>
      </div>
      <details open className="text-sm">
        <summary className="cursor-pointer font-medium">Error details</summary>
        <p className="mt-2 font-mono text-danger">{message}</p>
        {stack && (
          <pre className="mt-2 max-h-80 overflow-auto rounded-md border border-border bg-code p-3 text-xs">{stack}</pre>
        )}
      </details>
    </div>
  );
}
