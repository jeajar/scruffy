import { Button } from "@/components/ui/button";
import type { PageSize } from "@/hooks/usePageSize";

type PaginationProps = {
  page: number;
  pageSize: PageSize;
  total: number;
  onPageChange: (page: number) => void;
  onPageSizeChange: (pageSize: PageSize) => void;
  pageSizes?: PageSize[];
};

const DEFAULT_PAGE_SIZES: PageSize[] = [25, 50, null];

export function Pagination({
  page,
  pageSize,
  total,
  onPageChange,
  onPageSizeChange,
  pageSizes = DEFAULT_PAGE_SIZES,
}: PaginationProps) {
  const effectivePageSize = pageSize ?? Math.max(total, 1);
  const totalPages =
    pageSize === null ? 1 : Math.max(1, Math.ceil(total / effectivePageSize));
  const boundedPage = Math.max(1, Math.min(page, totalPages));
  const start = total === 0 ? 0 : (boundedPage - 1) * effectivePageSize + 1;
  const end =
    total === 0 ? 0 : Math.min(total, boundedPage * effectivePageSize);
  const isPrevDisabled = boundedPage <= 1;
  const isNextDisabled = boundedPage >= totalPages;

  return (
    <div className="mt-4 flex flex-col gap-3 border-t border-gray-700 pt-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-center gap-2">
        <span className="text-sm text-gray-400">Show</span>
        {pageSizes.map((option) => {
          const isActive = option === pageSize;
          return (
            <Button
              key={option ?? "all"}
              type="button"
              variant="outline"
              size="sm"
              className={
                isActive
                  ? "border-scruffy-teal bg-scruffy-teal text-white hover:bg-scruffy-teal"
                  : "border-gray-600 text-gray-300 hover:bg-gray-700 hover:text-white"
              }
              onClick={() => onPageSizeChange(option)}
            >
              {option ?? "All"}
            </Button>
          );
        })}
      </div>

      <div className="flex flex-wrap items-center gap-3 sm:justify-end">
        <span className="text-sm text-gray-400">
          Showing {start}-{end} of {total}
        </span>
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="border-gray-600 text-gray-300 hover:bg-gray-700 hover:text-white"
          disabled={isPrevDisabled}
          onClick={() => onPageChange(boundedPage - 1)}
        >
          Prev
        </Button>
        <span className="hidden text-sm text-gray-400 sm:inline">
          Page {boundedPage} of {totalPages}
        </span>
        <Button
          type="button"
          variant="outline"
          size="sm"
          className="border-gray-600 text-gray-300 hover:bg-gray-700 hover:text-white"
          disabled={isNextDisabled}
          onClick={() => onPageChange(boundedPage + 1)}
        >
          Next
        </Button>
      </div>
    </div>
  );
}
