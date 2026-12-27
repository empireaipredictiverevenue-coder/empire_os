import { createLibrary, defineComponent } from "@openuidev/react-lang";
import { z } from "zod/v4";

const AthenaOverview = defineComponent({
  name: "AthenaOverview",
  description:
    "Read-only ATHENA cognitive control-plane status, capability registry and explicit availability boundaries.",
  props: z.object({
    connectionState: z.string(),
    observedAt: z.string(),
    authorityMode: z.string(),
    executionAuthority: z.string(),
    humanLevelAgiClaim: z.string(),
    asiClaim: z.string(),
    currentEngines: z.string(),
    futureSlots: z.string(),
    capabilityCount: z.string(),
    capabilityRows: z.string(),
    generationStatus: z.string(),
    sourceNote: z.string(),
  }),
  component: ({ props }) => {
    const connected = props.connectionState === "CONNECTED";
    const partial = props.connectionState === "PARTIAL";

    return (
      <section className="space-y-5">
        <header className="flex flex-wrap items-start justify-between gap-4 border-b border-white/10 pb-5">
          <div>
            <p className="text-[10px] font-semibold uppercase tracking-[0.24em] text-cyan-300">
              Empire AI · Cognitive Fabric
            </p>
            <h2 className="mt-2 text-2xl font-semibold tracking-tight text-white">
              ATHENA Intelligence Workbench
            </h2>
            <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-400">
              General intelligence research, cognitive control and governed capability visibility.
            </p>
          </div>
          <span
            className={[
              "rounded-full border px-3 py-1.5 text-[10px] font-bold uppercase tracking-[0.16em]",
              connected
                ? "border-emerald-300/30 bg-emerald-300/10 text-emerald-200"
                : partial
                  ? "border-amber-300/30 bg-amber-300/10 text-amber-200"
                  : "border-rose-300/25 bg-rose-300/10 text-rose-200",
            ].join(" ")}
          >
            {props.connectionState}
          </span>
        </header>

        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          <div className="rounded-2xl border border-white/10 bg-white/[0.035] p-4">
            <p className="text-[10px] uppercase tracking-[0.16em] text-slate-500">Authority mode</p>
            <p className="mt-3 text-xl font-semibold text-white">{props.authorityMode}</p>
            <p className="mt-1 text-xs text-slate-500">Inherited governance boundary</p>
          </div>
          <div className="rounded-2xl border border-white/10 bg-white/[0.035] p-4">
            <p className="text-[10px] uppercase tracking-[0.16em] text-slate-500">Execution authority</p>
            <p className="mt-3 text-xl font-semibold text-white">{props.executionAuthority}</p>
            <p className="mt-1 text-xs text-slate-500">This control plane does not execute tasks</p>
          </div>
          <div className="rounded-2xl border border-white/10 bg-white/[0.035] p-4">
            <p className="text-[10px] uppercase tracking-[0.16em] text-slate-500">Registered capabilities</p>
            <p className="mt-3 text-xl font-semibold text-white">{props.capabilityCount}</p>
            <p className="mt-1 text-xs text-slate-500">Only counted when registry data validates</p>
          </div>
          <div className="rounded-2xl border border-white/10 bg-white/[0.035] p-4">
            <p className="text-[10px] uppercase tracking-[0.16em] text-slate-500">Human-level AGI claim</p>
            <p className="mt-3 text-xl font-semibold text-white">{props.humanLevelAgiClaim}</p>
            <p className="mt-1 text-xs text-slate-500">Claim discipline, not a capability score</p>
          </div>
          <div className="rounded-2xl border border-white/10 bg-white/[0.035] p-4">
            <p className="text-[10px] uppercase tracking-[0.16em] text-slate-500">ASI claim</p>
            <p className="mt-3 text-xl font-semibold text-white">{props.asiClaim}</p>
            <p className="mt-1 text-xs text-slate-500">Future compatibility is not availability</p>
          </div>
          <div className="rounded-2xl border border-white/10 bg-white/[0.035] p-4">
            <p className="text-[10px] uppercase tracking-[0.16em] text-slate-500">Observed at</p>
            <p className="mt-3 break-all text-sm font-semibold text-white">{props.observedAt}</p>
            <p className="mt-1 text-xs text-slate-500">Server-side observation time</p>
          </div>
        </div>

        <div className="grid gap-4 xl:grid-cols-2">
          <section className="rounded-2xl border border-white/10 bg-black/20 p-5">
            <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-cyan-300">
              Current execution engines
            </p>
            <p className="mt-3 text-sm leading-6 text-slate-200">{props.currentEngines}</p>
          </section>
          <section className="rounded-2xl border border-white/10 bg-black/20 p-5">
            <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-violet-300">
              Future compatibility slots
            </p>
            <p className="mt-3 text-sm leading-6 text-slate-200">{props.futureSlots}</p>
            <p className="mt-2 text-xs text-slate-500">
              Compatibility slots are not evidence that future AGI or ASI systems are available.
            </p>
          </section>
        </div>

        <section className="rounded-2xl border border-white/10 bg-black/20 p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-cyan-300">
                Governed capability registry
              </p>
              <h3 className="mt-1 text-lg font-semibold text-white">Capability and approval boundaries</h3>
            </div>
            <span className="rounded-full border border-white/10 px-3 py-1 text-[10px] uppercase tracking-wider text-slate-400">
              Read only
            </span>
          </div>
          <pre className="mt-4 whitespace-pre-wrap break-words rounded-xl bg-black/30 p-4 font-mono text-xs leading-6 text-slate-300">
            {props.capabilityRows}
          </pre>
        </section>

        <section className="rounded-2xl border border-amber-300/20 bg-amber-300/[0.045] p-5">
          <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-amber-200">
            Generation and autonomy boundary
          </p>
          <p className="mt-2 text-sm leading-6 text-slate-200">{props.generationStatus}</p>
        </section>

        <p className="text-xs leading-5 text-slate-500">{props.sourceNote}</p>
      </section>
    );
  },
});

const RoutePreview = defineComponent({
  name: "RoutePreview",
  description:
    "A non-executing preview of the EmpireOS intelligence route selected for a task.",
  props: z.object({
    task: z.string(),
    engine: z.string(),
    intelligenceClass: z.string(),
    provider: z.string(),
    model: z.string(),
    route: z.string(),
    rationale: z.string(),
    executionAuthority: z.string(),
  }),
  component: ({ props }) => (
    <section className="rounded-2xl border border-cyan-300/20 bg-cyan-300/[0.045] p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.16em] text-cyan-200">
            Intelligence router · preview
          </p>
          <h3 className="mt-1 text-lg font-semibold text-white">Recommended cognitive route</h3>
        </div>
        <span className="rounded-full border border-cyan-300/25 px-3 py-1 text-[10px] font-bold uppercase tracking-wider text-cyan-100">
          No execution
        </span>
      </div>
      <div className="mt-4 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {[
          ["Task", props.task],
          ["Engine", props.engine],
          ["Intelligence class", props.intelligenceClass],
          ["Provider", props.provider],
          ["Model", props.model],
          ["Route", props.route],
        ].map(([label, value]) => (
          <div key={label} className="rounded-xl border border-white/8 bg-black/20 p-3">
            <p className="text-[10px] uppercase tracking-wider text-slate-500">{label}</p>
            <p className="mt-2 break-words text-sm font-semibold text-slate-100">{value}</p>
          </div>
        ))}
      </div>
      <p className="mt-4 text-sm leading-6 text-slate-300">{props.rationale}</p>
      <p className="mt-3 text-xs text-slate-500">Execution authority: {props.executionAuthority}. This is routing selection only; no model inference or task execution occurred.</p>
    </section>
  ),
});

export const athenaLibrary = createLibrary({
  root: "AthenaOverview",
  components: [AthenaOverview, RoutePreview],
});

export const athenaRoutePreviewLibrary = createLibrary({
  root: "RoutePreview",
  components: [RoutePreview],
});