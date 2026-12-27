"use client";

import { useState, type FormEvent } from "react";
import { Renderer } from "@openuidev/react-lang";
import {
  athenaLibrary,
  athenaRoutePreviewLibrary,
} from "@/lib/athena-openui-library";
import { buildAthenaRoutePreviewResponse } from "@/lib/athena-openui-response";

type RoutePreviewResponse = {
  data?: {
    task: string;
    engine: string;
    intelligenceClass: string;
    provider: string;
    model: string;
    route: string;
    rationale: string;
    executionAuthority: string;
  };
  error?: string;
};

export default function AthenaWorkbench({
  overviewResponse,
}: {
  overviewResponse: string;
}) {
  const [goal, setGoal] = useState("");
  const [previewResponse, setPreviewResponse] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function previewRoute(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const normalizedGoal = goal.trim();
    if (normalizedGoal.length < 3 || normalizedGoal.length > 2000) {
      setError("Enter an objective between 3 and 2,000 characters.");
      return;
    }

    setPending(true);
    setError(null);
    setPreviewResponse(null);

    try {
      const response = await fetch("/api/athena/route-preview", {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ goal: normalizedGoal }),
        cache: "no-store",
      });
      const payload = (await response.json()) as RoutePreviewResponse;

      if (!response.ok || !payload.data) {
        setError(payload.error ?? "route_preview_unavailable");
        return;
      }

      setPreviewResponse(buildAthenaRoutePreviewResponse(payload.data));
    } catch {
      setError("route_preview_request_failed");
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="space-y-6">
      <Renderer
        response={overviewResponse}
        library={athenaLibrary}
        isStreaming={false}
      />

      <section className="rounded-2xl border border-white/10 bg-[#09131b]/90 p-5 shadow-2xl shadow-black/20">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.18em] text-cyan-300">
            Cognitive compute · observe only
          </p>
          <h2 className="mt-2 text-xl font-semibold text-white">
            Preview an intelligence route
          </h2>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-400">
            Submit a research question or objective to the existing EmpireOS intelligence router.
            This selects and explains a candidate route only; it does not call the model, create a task,
            change state or execute an action.
          </p>
        </div>

        <form onSubmit={previewRoute} className="mt-5 space-y-3">
          <label htmlFor="athena-goal" className="block text-xs font-semibold uppercase tracking-wider text-slate-400">
            Objective or research question
          </label>
          <textarea
            id="athena-goal"
            value={goal}
            onChange={(event) => setGoal(event.target.value)}
            maxLength={2000}
            rows={4}
            placeholder="Describe the problem, question or research objective to preview its cognitive route…"
            className="w-full resize-y rounded-xl border border-white/10 bg-black/30 px-4 py-3 text-sm leading-6 text-white outline-none transition placeholder:text-slate-600 focus:border-cyan-300/50 focus:ring-2 focus:ring-cyan-300/10"
          />
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-[11px] text-slate-500">{goal.length}/2000 characters · no prompt is retained by this UI</p>
            <button
              type="submit"
              disabled={pending || goal.trim().length < 3}
              className="rounded-xl border border-cyan-300/30 bg-cyan-300/10 px-4 py-2.5 text-xs font-bold uppercase tracking-wider text-cyan-100 transition hover:bg-cyan-300/15 disabled:cursor-not-allowed disabled:opacity-40"
            >
              {pending ? "Previewing route…" : "Preview intelligence route"}
            </button>
          </div>
        </form>

        {error ? (
          <p role="alert" className="mt-4 rounded-xl border border-amber-300/20 bg-amber-300/[0.06] p-3 text-xs text-amber-100">
            Route preview unavailable: {error}
          </p>
        ) : null}

        {previewResponse ? (
          <div className="mt-5">
            <Renderer
              response={previewResponse}
              library={athenaRoutePreviewLibrary}
              isStreaming={false}
            />
          </div>
        ) : null}
      </section>
    </div>
  );
}