import { useEffect, useState } from "react";

/** useState that remembers its value in localStorage (a per-browser convenience). */
export function useStoredState<T>(key: string, initial: T, isValid: (value: unknown) => value is T) {
  const [value, setValue] = useState<T>(() => {
    try {
      const saved = localStorage.getItem(key);
      if (saved !== null) {
        const parsed: unknown = JSON.parse(saved);
        if (isValid(parsed)) return parsed;
      }
    } catch {
      // storage unavailable or bad JSON: use the default
    }
    return initial;
  });
  useEffect(() => {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch {
      // ignore: the value just won't persist
    }
  }, [key, value]);
  return [value, setValue] as const;
}

export const isBoolean = (v: unknown): v is boolean => typeof v === "boolean";
export const isNumber = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
