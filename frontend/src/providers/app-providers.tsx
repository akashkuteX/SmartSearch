"use client";

import type { ReactNode } from "react";
import { Toaster } from "sonner";
import { useTheme } from "next-themes";
import { QueryProvider } from "./query-provider";
import { UserProvider } from "./user-provider";
import { ThemeProvider } from "./theme-provider";

function AppToaster() {
  const { resolvedTheme } = useTheme();

  return (
    <Toaster
      theme={resolvedTheme === "dark" ? "dark" : "light"}
      position="bottom-right"
      richColors
      closeButton
    />
  );
}

export function AppProviders({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider>
      <QueryProvider>
        <UserProvider>
          {children}
          <AppToaster />
        </UserProvider>
      </QueryProvider>
    </ThemeProvider>
  );
}