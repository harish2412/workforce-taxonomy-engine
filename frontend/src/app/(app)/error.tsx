"use client";
import { ErrorState } from "@/components/common/states";
import { Button } from "@/components/ui/button";

export default function AppError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <ErrorState
      title="This view could not be rendered"
      className="min-h-[60vh]"
      action={<Button onClick={reset}>Try again</Button>}
    >
      {error.message.includes("Snapshot") ? error.message : "An unexpected error occurred while loading the snapshot."}
      {error.digest ? <div className="num mt-2 text-faint">ref {error.digest}</div> : null}
    </ErrorState>
  );
}
