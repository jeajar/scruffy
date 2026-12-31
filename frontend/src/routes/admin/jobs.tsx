import { createFileRoute } from "@tanstack/react-router";
import { useState } from "react";
import { JobCard } from "@/components/JobCard";
import { JobRunCard } from "@/components/JobRunCard";
import { Layout } from "@/components/layout";
import { Pagination } from "@/components/ui/pagination";
import { Skeleton } from "@/components/ui/skeleton";
import { useJobRuns } from "@/hooks/useJobRuns";
import { usePageSize } from "@/hooks/usePageSize";
import { useSchedules } from "@/hooks/useSchedules";
import type { JobType } from "@/lib/api";

export const Route = createFileRoute("/admin/jobs")({
  component: JobsPage,
});

const JOB_TYPES: JobType[] = ["process", "check", "digest"];

function JobsPage() {
  const { schedules, error } = useSchedules();

  return (
    <Layout>
      <div className="px-4 sm:px-0">
        <h1 className="text-2xl font-semibold text-white">Jobs</h1>
        {!schedules && error ? (
          <LoadError what="schedules" error={error} />
        ) : (
          <div className="mt-4 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {JOB_TYPES.map((jobType) =>
              schedules ? (
                <JobCard
                  key={jobType}
                  jobType={jobType}
                  schedule={schedules.find((s) => s.job_type === jobType)}
                />
              ) : (
                <Skeleton key={jobType} className="h-60" />
              )
            )}
          </div>
        )}
        <History />
      </div>
    </Layout>
  );
}

function History() {
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = usePageSize();
  const [expandedId, setExpandedId] = useState<number>();
  const { data, error } = useJobRuns(page, pageSize);

  const total = data?.total ?? 0;
  const totalPages = pageSize ? Math.max(1, Math.ceil(total / pageSize)) : 1;
  if (data && page > totalPages) setPage(totalPages);

  return (
    <section aria-label="History" className="mt-8">
      <h2 className="text-lg font-semibold text-white">History</h2>
      {!data && error ? (
        <LoadError what="history" error={error} />
      ) : !data ? (
        <div className="mt-4 space-y-3">
          {[1, 2, 3, 4].map((i) => (
            <Skeleton key={i} className="h-[72px]" />
          ))}
        </div>
      ) : total === 0 ? (
        <p className="mt-2 text-sm text-gray-400">No jobs have run yet.</p>
      ) : (
        <>
          <ul className="mt-4 space-y-3">
            {data.items.map((run) => (
              <JobRunCard
                key={run.id}
                run={run}
                expanded={expandedId === run.id}
                onToggle={() =>
                  setExpandedId(expandedId === run.id ? undefined : run.id)
                }
              />
            ))}
          </ul>
          <Pagination
            page={page}
            pageSize={pageSize}
            total={total}
            onPageChange={setPage}
            onPageSizeChange={(size) => {
              setPageSize(size);
              setPage(1);
            }}
          />
        </>
      )}
    </section>
  );
}

function LoadError({ what, error }: { what: string; error: Error }) {
  return (
    <p role="alert" className="mt-4 text-sm text-red-400">
      Unable to load {what}: {error.message}
    </p>
  );
}
