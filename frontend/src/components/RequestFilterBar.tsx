import { useEffect, useRef, useState, type ReactNode } from "react";
import {
  ArrowDownWideNarrow,
  Clapperboard,
  Filter,
  Search,
  SlidersHorizontal,
  User,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { RequestFilters } from "@/lib/requests";
import { cn } from "@/lib/utils";

interface RequestFilterBarProps {
  filters: RequestFilters;
  /** `replace` keeps typing from filling the browser history. */
  onChange: (changes: RequestFilters, replace?: boolean) => void;
}

export function RequestFilterBar({ filters, onChange }: RequestFilterBarProps) {
  const [open, setOpen] = useState(false);
  const searchRef = useRef<HTMLInputElement>(null);
  const activeCount = [
    filters.type,
    filters.show,
    filters.mine,
    filters.sort,
  ].filter(Boolean).length;

  // Follow the URL (back button, clear) without fighting whoever is typing
  useEffect(() => {
    const input = searchRef.current;
    if (input && input !== document.activeElement) {
      input.value = filters.q ?? "";
    }
  }, [filters.q]);

  return (
    <div className="mt-4 flex flex-col gap-2 lg:flex-row">
      <div className="flex gap-2 lg:flex-1">
        <div className="relative min-w-0 flex-1">
          <Search
            className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-gray-400"
            aria-hidden
          />
          <Input
            ref={searchRef}
            type="search"
            className="h-10 pl-9"
            placeholder="Search titles"
            aria-label="Search titles"
            defaultValue={filters.q}
            onChange={(e) => onChange({ q: e.target.value || undefined }, true)}
          />
        </div>
        <Button
          variant="outline"
          className="h-10 border-gray-600 sm:hidden"
          aria-expanded={open}
          aria-controls="request-filters"
          onClick={() => setOpen(!open)}
        >
          <SlidersHorizontal aria-hidden />
          Filters{activeCount > 0 && ` (${activeCount})`}
        </Button>
      </div>

      <div
        id="request-filters"
        className={cn(
          "flex-col gap-2 sm:flex sm:flex-row",
          open ? "flex" : "hidden"
        )}
      >
        <FilterSelect
          label="Type"
          icon={<Clapperboard className="h-4 w-4" />}
          value={filters.type}
          onChange={(type) => onChange({ type })}
          options={{ "": "All types", movie: "Movies", tv: "TV shows" }}
        />
        <FilterSelect
          label="Show"
          icon={<Filter className="h-4 w-4" />}
          value={filters.show}
          onChange={(show) => onChange({ show })}
          options={{
            "": "All requests",
            leaving: "Leaving soon",
            extended: "Extended",
            processing: "Processing",
          }}
        />
        <FilterSelect
          label="Sort by"
          icon={<ArrowDownWideNarrow className="h-4 w-4" />}
          value={filters.sort}
          onChange={(sort) => onChange({ sort })}
          options={{
            "": "Days left",
            title: "Title",
            size: "Size",
            requested: "Recently requested",
          }}
        />
        <Button
          variant="outline"
          className={cn(
            "h-10 border-gray-600",
            filters.mine && "bg-secondary text-secondary-foreground"
          )}
          aria-pressed={filters.mine ?? false}
          onClick={() => onChange({ mine: filters.mine ? undefined : true })}
        >
          <User aria-hidden />
          My requests
        </Button>
      </div>
    </div>
  );
}

function FilterSelect<T extends string>({
  label,
  icon,
  value,
  onChange,
  options,
}: {
  label: string;
  icon: ReactNode;
  value: T | undefined;
  onChange: (value: T | undefined) => void;
  options: Record<T | "", string>;
}) {
  return (
    <div className="flex h-10 min-w-0 shrink-0 overflow-hidden rounded-md border border-gray-600 focus-within:ring-1 focus-within:ring-ring sm:flex-1 lg:flex-none">
      <span
        aria-hidden
        className="flex items-center bg-scruffy-dark px-3 text-gray-300"
      >
        {icon}
      </span>
      <select
        aria-label={label}
        className="min-w-0 flex-1 bg-scruffy-darker px-2 text-sm text-white focus:outline-hidden"
        value={value ?? ""}
        onChange={(e) => onChange((e.target.value || undefined) as T)}
      >
        {Object.entries<string>(options).map(([key, text]) => (
          <option key={key} value={key}>
            {text}
          </option>
        ))}
      </select>
    </div>
  );
}
