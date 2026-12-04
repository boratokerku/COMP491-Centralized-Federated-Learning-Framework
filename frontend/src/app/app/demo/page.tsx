import type { Metadata } from "next";
import { PageHeader } from "@/components/ui";
import { requireUser } from "@/lib/auth/guard";
import { DemoControl } from "./demo-control";

export const metadata: Metadata = { title: "Demo control" };

export default async function Demo() {
  await requireUser("/app/demo");
  return (
    <div className="space-y-4">
      <PageHeader
        title="Demo control"
        description="Run a full federation on the presenting machine: start the server, the client sites and a run in one step, take a site down to show a dropout, and follow every round."
      />
      <DemoControl />
    </div>
  );
}
