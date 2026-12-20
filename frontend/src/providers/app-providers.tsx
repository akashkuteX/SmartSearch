"use client";

import type { ReactNode } from "react";
import { Toaster } from "sonner";
import { QueryProvider } from "./query-provider";
import { UserProvider } from "./user-provider";

export function AppProviders({ children }: { children: ReactNode }) {
  return (
    <QueryProvider>
      <UserProvider>
        {children}
        <Toaster
          position="bottom-right"
          richColors
          closeButton
        />
      </UserProvider>
    </QueryProvider>
  );
}