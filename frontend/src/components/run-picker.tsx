import Link from "next/link";
import { Badge, pillClass } from "@/components/ui";
import { shortId } from "@/lib/format";
import { listRuns } from "@/lib/queries";

/** Pills to switch between runs; `param` is the query parameter the page reads. */
export async function RunPicker({
  base,
  param,
  current,
}: {
  base: string;
  param: string;
  current: string;
}) {
  const { runs } = await listRuns({ limit: 8, offset: 0 });
  return (
    <div className="flex flex-wrap items-center gap-2 text-sm">
      <span className="text-sm text-text-3">Run</span>
      {runs.map((r) => {
        const active = r.run_id === current;
        return (
          <Link
            key={r.run_id}
            href={`${base}?${param}=${r.run_id}`}
            aria-current={active ? "true" : undefined}
            className={pillClass(active)}
          >
            {r.name} <span className={`font-mono text-xs ${active ? "text-on-accent/70" : "text-text-3"}`}>{shortId(r.run_id)}</span>
            {active ? <span className="text-xs">{r.status.replaceAll("_", " ").toLowerCase()}</span> : <Badge value={r.status} />}
          </Link>
        );
      })}
    </div>
  );
}
