import Link from "next/link";
import { connection } from "next/server";
import AthenaWorkbench from "./athena-workbench";
import { getAthenaOverview } from "@/lib/athena-api";
import { buildAthenaOverviewResponse } from "@/lib/athena-openui-response";

export const metadata = {
  title: "ATHENA · Intelligence Workbench",
  description: "Empire AI cognitive control-plane visibility and governed intelligence routing.",
};

export default async function AthenaPage() {
  await connection();
  const overview = await getAthenaOverview();
  const overviewResponse = buildAthenaOverviewResponse(overview);

  return (
    <main className="min-h-screen bg-[#061018] text-slate-100">
      <div className="pointer-events-none fixed inset-0 opacity-[0.035] [background-image:linear-gradient(rgba(255,255,255,.35)_1px,transparent_1px),linear-gradient(90deg,rgba(255,255,255,.35)_1px,transparent_1px)] [background-size:44px_44px]" />
      <div className="relative mx-auto max-w-[1600px] px-5 py-6 lg:px-10 lg:py-9">
        <header className="mb-7 border-b border-white/10 pb-6">
          <div className="flex flex-wrap items-center gap-4">
            <Link
              href="/founder"
              className="text-xs font-semibold uppercase tracking-[0.16em] text-cyan-300 transition hover:text-cyan-100"
            >
              ← Empire Founder Console
            </Link>
            <Link
              href="/"
              className="text-xs font-semibold uppercase tracking-[0.16em] text-slate-500 transition hover:text-slate-200"
            >
              Search Command Centre
            </Link>
          </div>
          <p className="mt-6 text-[10px] font-semibold uppercase tracking-[0.24em] text-cyan-300">
            Empire AI · Frontier intelligence
          </p>
          <h1 className="mt-2 text-4xl font-semibold tracking-[-0.04em] text-white md:text-5xl">
            ATHENA
          </h1>
          <p className="mt-3 max-w-3xl text-sm leading-6 text-slate-400">
            The cognitive and AGI workbench. OpenUI renders governed system projections while
            EmpireOS remains the source of truth for capabilities, model routing and authority.
          </p>
        </header>

        <AthenaWorkbench overviewResponse={overviewResponse} />
      </div>
    </main>
  );
}