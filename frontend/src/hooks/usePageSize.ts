import { useState } from "react";

/** null means "all". */
export type PageSize = 25 | 50 | 100 | null;

const toKey = (size: PageSize) => String(size ?? "all");

export function usePageSize(
  storageKey = "scruffy_page_size",
  allowed: PageSize[] = [25, 50, null]
) {
  const [pageSize, setPageSize] = useState<PageSize>(() => {
    const stored = localStorage.getItem(storageKey);
    const index = allowed.findIndex((size) => toKey(size) === stored);
    return index === -1 ? 25 : allowed[index];
  });

  const savePageSize = (value: PageSize) => {
    localStorage.setItem(storageKey, toKey(value));
    setPageSize(value);
  };

  return [pageSize, savePageSize] as const;
}
