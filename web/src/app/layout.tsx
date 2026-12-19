import type { Metadata } from "next";
import { Geist_Mono, Figtree } from "next/font/google";
import "./globals.css";
import { cn } from "@/shared/lib/utils";

import { QueryProvider } from "@/shared/api/query-provider";
import { AppShell } from "@/shared/layout/AppShell";
import { SessionExpiryListener } from "@/features/auth/components/SessionExpiryListener";
import { UserMenu } from "@/features/auth/components/UserMenu";
import { CartLink } from "@/features/cart/components/CartLink";
import { NotificationBell } from "@/features/notifications/components/NotificationBell";
import { Toaster } from "@/shared/ui/sonner";

const figtree = Figtree({
  subsets: ["latin", "latin-ext"],
  variable: "--font-sans",
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin", "latin-ext"],
});

export const metadata: Metadata = {
  title: { default: "Infillo", template: "%s | Infillo" },
  description: "Sklep z wydrukami 3D",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="pl"
      className={cn(
        "h-full",
        "antialiased",
        geistMono.variable,
        "font-sans",
        figtree.variable,
      )}
    >
      <head>
        {/* Base colors of the visitor's theme come from the database through a route handler, outside the bundle (D17, D65) */}
        {/* eslint-disable-next-line @next/next/no-css-tags */}
        <link rel="stylesheet" href="/theme.css" />
      </head>
      <body className="flex min-h-full flex-col">
        <QueryProvider>
          <SessionExpiryListener />
          <AppShell
            headerActions={
              <>
                <CartLink />
                <NotificationBell />
                <UserMenu />
              </>
            }
          >
            {children}
          </AppShell>
        </QueryProvider>
        <Toaster />
      </body>
    </html>
  );
}
