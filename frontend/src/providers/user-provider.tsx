"use client";

import {
  createContext,
  useContext,
  useSyncExternalStore,
  type ReactNode,
} from "react";

const STORAGE_KEY = "smartsearch_user_id";

const UserContext = createContext<string | null>(null);

let memoryUserId: string | null = null;

function getUserId(): string {
  if (memoryUserId) return memoryUserId;

  try {
    const existing = localStorage.getItem(STORAGE_KEY);

    if (existing) {
      memoryUserId = existing;
      return existing;
    }
  } catch {
    // Storage may be unavailable.
  }

  memoryUserId = `user-${crypto.randomUUID()}`;

  try {
    localStorage.setItem(STORAGE_KEY, memoryUserId);
  } catch {
    // Retain identity in memory for this session.
  }

  return memoryUserId;
}

function subscribe() {
  return () => {};
}

function getServerSnapshot() {
  return null;
}

export function UserProvider({ children }: { children: ReactNode }) {
  const userId = useSyncExternalStore(
    subscribe,
    getUserId,
    getServerSnapshot
  );

  return (
    <UserContext.Provider value={userId}>
      {children}
    </UserContext.Provider>
  );
}

export function useUserId() {
  return useContext(UserContext);
}