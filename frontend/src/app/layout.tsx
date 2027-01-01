import type { Metadata, Viewport } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import { Toaster } from "sonner";
import "@/styles/globals.css";
import { AppShell } from "@/components/layout/app-shell";
import { ThemeProvider } from "@/components/layout/theme-provider";
import { AppProvider } from "@/hooks/use-app-context";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
  display: "swap",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  variable: "--font-jetbrains-mono",
  display: "swap",
});

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 5,
  interactiveWidget: "resizes-content",
};

export const metadata: Metadata = {
  title: "AI Work Assistant",
  description:
    "Modern AI productivity workspace powered by FastAPI and Google Gemini — Smart Chat, Email, Documents, Decisions, Tasks, Language, Interview Coach, and Data Extraction.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning className={`${inter.variable} ${jetbrainsMono.variable}`}>
      <body className="min-h-screen font-sans antialiased">
        <ThemeProvider>
          <AppProvider>
            <AppShell>{children}</AppShell>
            <Toaster richColors position="bottom-right" />
          </AppProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
