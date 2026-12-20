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

// Generate an ID that also works over local-network HTTP.
function generateUserId(): string {
  const bytes = new Uint8Array(16);
  crypto.getRandomValues(bytes);

  const id = Array.from(bytes, (byte) =>
    byte.toString(16).padStart(2, "0")
  ).join("");

  return `user-${id}`;
}

// Retrieve or create a persistent anonymous identity.
function getUserId(): string {
  if (memoryUserId) return memoryUserId;

  try {
    const existing = localStorage.getItem(STORAGE_KEY);

    if (existing) {
      memoryUserId = existing;
      return existing;
    }
  } catch {
    // Browser storage may be unavailable.
  }

  memoryUserId = generateUserId();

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

// Prevent hydration mismatches during server rendering.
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