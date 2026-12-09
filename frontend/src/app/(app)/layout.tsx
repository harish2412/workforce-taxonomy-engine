import { AppShell } from "@/components/shell/app-shell";
import { loadSnapshot } from "@/lib/data/server";

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const m = await loadSnapshot("manifest");
  return (
    <AppShell snapshotVersion={m.snapshotVersion} generatedAt={m.generatedAt}>
      {children}
    </AppShell>
  );
}
