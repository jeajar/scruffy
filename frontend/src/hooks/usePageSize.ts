import { useState } from "react";

const STORAGE_KEY = "scruffy_page_size";

/** null means "all". */
export type PageSize = 25 | 50 | null;

function readPageSize(): PageSize {
  const stored = localStorage.getItem(STORAGE_KEY);
  if (stored === "all") return null;
  return stored === "50" ? 50 : 25;
}

export function usePageSize() {
  const [pageSize, setPageSize] = useState(readPageSize);

  const savePageSize = (value: PageSize) => {
    localStorage.setItem(STORAGE_KEY, String(value ?? "all"));
    setPageSize(value);
  };

  return [pageSize, savePageSize] as const;
}
