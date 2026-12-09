import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="flex min-h-dvh flex-col items-center justify-center gap-3 p-6 text-center">
      <div className="num text-xs text-faint">404</div>
      <h1 className="text-lg font-semibold">This page or record does not exist</h1>
      <p className="max-w-sm text-sm text-muted">The link may point to a topic, task or posting that is not part of the current snapshot.</p>
      <Button asChild variant="secondary"><Link href="/">Back to home</Link></Button>
    </div>
  );
}
