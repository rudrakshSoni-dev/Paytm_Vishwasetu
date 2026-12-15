import { setRequestLocale } from "next-intl/server";
import { AppShell } from "@/components/app/AppShell";
import { WorkspaceProvider } from "@/components/app/workspace";

export default async function AppLayout({ children, params }: LayoutProps<"/[locale]/app">) {
  const { locale } = await params;
  setRequestLocale(locale);
  return (
    <WorkspaceProvider>
      <AppShell>{children}</AppShell>
    </WorkspaceProvider>
  );
}
