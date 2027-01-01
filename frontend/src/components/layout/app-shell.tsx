"use client";

import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { CommandPalette } from "@/components/layout/command-palette";
import { Header } from "@/components/layout/header";
import { Sidebar } from "@/components/layout/sidebar";
import { useAppContext } from "@/hooks/use-app-context";

export function AppShell({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const { setCommandOpen, sidebarCollapsed, setSidebarCollapsed } = useAppContext();

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const mod = e.metaKey || e.ctrlKey;
      if (mod && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCommandOpen(true);
      } else if (mod && e.key.toLowerCase() === "b") {
        e.preventDefault();
        setSidebarCollapsed(!sidebarCollapsed);
      } else if (mod && e.shiftKey && e.key.toLowerCase() === "o") {
        e.preventDefault();
        router.push("/chat?new=1");
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [router, setCommandOpen, setSidebarCollapsed, sidebarCollapsed]);

  return (
    <div className="flex min-h-[100dvh] w-full bg-background">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <Header />
        <main className="flex-1 overflow-x-hidden">{children}</main>
      </div>
      <CommandPalette />
    </div>
  );
}
