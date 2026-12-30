import { createFileRoute, Link } from "@tanstack/react-router";
import { Fragment, useEffect, useState } from "react";
import { ChevronDown, ChevronRight, ListChecks, RefreshCw } from "lucide-react";
import { Layout } from "@/components/layout";
import { useJobRuns } from "@/hooks/useJobRuns";
import { usePageSize } from "@/hooks/usePageSize";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Pagination } from "@/components/ui/pagination";
import { cn } from "@/lib/utils";
import type { JobRunSummary, JobRunSummaryReminder } from "@/lib/api";

export const Route = createFileRoute("/admin/jobs")({
  component: JobsPage,
});

function formatDate(isoString: string): string {
  const date = new Date(isoString);
  return date.toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function hasDetails(summary: JobRunSummary): boolean {
  return Boolean(
    summary.reminders_sent?.length ||
    summary.needs_attention?.length ||
    summary.reminders?.length ||
    summary.deletions?.length ||
    summary.failures?.length ||
    summary.items_checked !== undefined
  );
}

const reminderText = (r: JobRunSummaryReminder) =>
  `${r.title} → ${r.email} (${r.days_left} days left)`;

function SummaryList({
  label,
  items = [],
  labelClassName = "text-gray-400",
}: {
  label: string;
  items?: string[];
  labelClassName?: string;
}) {
  if (items.length === 0) return null;
  return (
    <div>
      <span className={cn("font-medium", labelClassName)}>{label}: </span>
      <ul className="list-disc list-inside mt-1 space-y-0.5">
        {items.map((item, i) => (
          <li key={i}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

function JobRunSummaryContent({ summary }: { summary: JobRunSummary }) {
  // `reminders` is only set on runs recorded before sent/attention were split
  const isLegacy =
    !summary.reminders_sent?.length && !summary.needs_attention?.length;

  return (
    <div className="text-sm text-gray-300 space-y-3">
      {summary.items_checked !== undefined && (
        <div>
          <span className="font-medium text-gray-400">Items checked: </span>
          {summary.items_checked}
          {!!summary.needing_attention && (
            <span className="ml-2 text-gray-400">
              ({summary.needing_attention} needing attention)
            </span>
          )}
        </div>
      )}
      <SummaryList
        label="Reminders Sent"
        items={summary.reminders_sent?.map(reminderText)}
      />
      <SummaryList
        label="Needs Attention"
        items={summary.needs_attention?.map(reminderText)}
      />
      {isLegacy && (
        <SummaryList
          label="Reminders sent"
          items={summary.reminders?.map(reminderText)}
        />
      )}
      <SummaryList
        label="Failed"
        labelClassName="text-red-400"
        items={summary.failures?.map(
          (f) => `${f.title} (${f.action}): ${f.error}`
        )}
      />
      <SummaryList
        label="Deleted"
        items={summary.deletions?.map(
          (d) => `${d.title} (was requested by ${d.email})`
        )}
      />
    </div>
  );
}

function JobsPage() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = usePageSize();
  const { jobRuns, total, isLoading, error, refetch } = useJobRuns(
    page,
    pageSize
  );
  const [expandedId, setExpandedId] = useState<number | null>(null);

  const goToPage = (nextPage: number) => {
    setPage(nextPage);
    setExpandedId(null);
  };

  useEffect(() => {
    const totalPages =
      pageSize === null ? 1 : Math.max(1, Math.ceil(total / pageSize));
    if (page > totalPages) {
      setPage(totalPages);
    }
  }, [page, pageSize, total]);

  return (
    <Layout>
      <div className="px-4 sm:px-0">
        <div className="sm:flex sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-semibold text-white flex items-center gap-2">
              <ListChecks className="h-7 w-7" />
              Jobs
            </h1>
            <p className="mt-2 text-sm text-gray-400">
              History of check and process job runs.
            </p>
          </div>
        </div>

        <div className="mt-8">
          <Card className="bg-scruffy-dark border-gray-700 w-full">
            <CardHeader className="flex flex-col items-stretch gap-4 sm:flex-row sm:items-start sm:justify-between">
              <div>
                <CardTitle className="text-white">Job Runs</CardTitle>
                <CardDescription>
                  Recent check and process job executions with date and outcome.
                </CardDescription>
              </div>
              <Button
                onClick={() => refetch()}
                variant="outline"
                size="sm"
                className="shrink-0 border-gray-600 text-gray-300 hover:bg-gray-700 hover:text-white"
              >
                <RefreshCw className="h-4 w-4 mr-2" />
                Refresh
              </Button>
            </CardHeader>
            <CardContent>
              {error && (
                <div className="rounded-lg bg-red-900/20 border border-red-800 text-red-200 px-4 py-3 text-sm mb-4">
                  {error.message}
                </div>
              )}

              {isLoading ? (
                <p className="text-gray-400 text-sm">Loading...</p>
              ) : total === 0 ? (
                <p className="text-gray-400 text-sm">
                  No job runs recorded yet. Run a check or process job from{" "}
                  <Link
                    to="/admin/settings/schedules"
                    className="text-scruffy-teal hover:underline"
                  >
                    Schedules
                  </Link>{" "}
                  to see history.
                </p>
              ) : (
                <>
                  <div className="overflow-x-auto -mx-4 sm:mx-0">
                    <Table className="min-w-[500px]">
                      <TableHeader>
                        <TableRow className="border-gray-700 hover:bg-transparent">
                          <TableHead className="text-gray-400 w-10 sticky left-0 z-10 bg-scruffy-dark"></TableHead>
                          <TableHead className="text-gray-400">
                            Job Type
                          </TableHead>
                          <TableHead className="text-gray-400">Date</TableHead>
                          <TableHead className="text-gray-400">
                            Status
                          </TableHead>
                          <TableHead className="text-gray-400">Error</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {jobRuns.map((run) => (
                          <Fragment key={run.id}>
                            <TableRow className="border-gray-700 hover:bg-gray-800/50">
                              <TableCell className="w-10 py-2 sticky left-0 z-10 bg-scruffy-darker">
                                {run.summary && hasDetails(run.summary) ? (
                                  <Button
                                    variant="ghost"
                                    size="icon"
                                    className="min-h-[44px] min-w-[44px] text-gray-400 hover:text-white"
                                    onClick={() =>
                                      setExpandedId((id) =>
                                        id === run.id ? null : run.id
                                      )
                                    }
                                    aria-label={
                                      expandedId === run.id
                                        ? "Collapse details"
                                        : "Expand details"
                                    }
                                  >
                                    {expandedId === run.id ? (
                                      <ChevronDown className="h-4 w-4" />
                                    ) : (
                                      <ChevronRight className="h-4 w-4" />
                                    )}
                                  </Button>
                                ) : (
                                  <span className="w-8 inline-block" />
                                )}
                              </TableCell>
                              <TableCell className="text-white font-medium">
                                {run.job_type === "check" ? "Check" : "Process"}
                              </TableCell>
                              <TableCell className="text-gray-300">
                                {formatDate(run.finished_at)}
                              </TableCell>
                              <TableCell>
                                <Badge
                                  variant={
                                    run.success ? "default" : "destructive"
                                  }
                                  className={
                                    run.success
                                      ? "bg-green-600/80 hover:bg-green-600/80"
                                      : ""
                                  }
                                >
                                  {run.success ? "Success" : "Failed"}
                                </Badge>
                              </TableCell>
                              <TableCell className="text-gray-400 text-sm max-w-xs truncate">
                                {run.error_message ?? "-"}
                              </TableCell>
                            </TableRow>
                            {expandedId === run.id && run.summary && (
                              <TableRow className="border-gray-700 bg-gray-800/30">
                                <TableCell
                                  colSpan={5}
                                  className="py-3 pl-12 pr-4 align-top"
                                >
                                  <JobRunSummaryContent summary={run.summary} />
                                </TableCell>
                              </TableRow>
                            )}
                          </Fragment>
                        ))}
                      </TableBody>
                    </Table>
                  </div>
                  <Pagination
                    page={page}
                    pageSize={pageSize}
                    total={total}
                    onPageChange={goToPage}
                    onPageSizeChange={(nextPageSize) => {
                      setPageSize(nextPageSize);
                      goToPage(1);
                    }}
                  />
                </>
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </Layout>
  );
}
