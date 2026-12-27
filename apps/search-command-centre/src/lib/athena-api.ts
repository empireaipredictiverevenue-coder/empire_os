import { z } from "zod/v4";
import type { AthenaOverviewProjection, AthenaRouteProjection } from "@/lib/athena-openui-response";

const healthSchema = z.object({
  architecture: z.string(),
  human_level_agi_claimed: z.boolean(),
  asi_claimed: z.boolean(),
  mode: z.string(),
  execution_authority: z.string(),
  consequential_autonomy: z.boolean(),
  private_chain_of_thought_persisted: z.boolean(),
}).passthrough();

const capabilitySchema = z.object({
  key: z.string(),
  side_effect_class: z.string(),
  minimum_mode: z.string(),
  approval_required: z.boolean(),
  reversible: z.boolean(),
  description: z.string(),
});

const registrySchema = z.object({
  schema_version: z.string(),
  capabilities: z.array(capabilitySchema),
  wildcard_capabilities: z.boolean(),
  unrestricted_shell_capability: z.boolean(),
  unrestricted_database_capability: z.boolean(),
}).passthrough();

const architectureSchema = z.object({
  schema_version: z.string(),
  current_execution_engines: z.array(z.string()),
  future_compatibility_slots: z.array(z.string()),
  future_intelligence_currently_claimed_available: z.boolean(),
  authority_rule: z.string(),
  execution_authority: z.string(),
}).passthrough();

const routeSchema = z.object({
  task: z.string(),
  engine: z.string(),
  intelligence_class: z.string(),
  provider: z.string().nullable(),
  model: z.string().nullable(),
  route: z.string(),
  rationale: z.string(),
  execution_authority: z.string(),
}).passthrough();

type ApiResult<T> =
  | { ok: true; data: T }
  | { ok: false; reason: string; status?: number };

function apiBase(): string | null {
  const value =
    process.env.EMPIRE_API_BASE_URL?.trim() ||
    process.env.EMPIRE_SEARCH_API_BASE_URL?.trim();
  return value ? value.replace(/\/$/, "") : null;
}

async function getJson(path: string): Promise<ApiResult<unknown>> {
  const base = apiBase();
  if (!base) return { ok: false, reason: "api_base_not_configured" };

  try {
    const response = await fetch(base + path, {
      cache: "no-store",
      headers: { Accept: "application/json" },
      signal: AbortSignal.timeout(3500),
    });
    if (!response.ok) {
      return { ok: false, reason: "agi_api_http_" + response.status, status: response.status };
    }
    return { ok: true, data: await response.json() };
  } catch {
    return { ok: false, reason: "agi_api_unreachable" };
  }
}

export async function getAthenaOverview(): Promise<AthenaOverviewProjection> {
  const observedAt = new Date().toISOString();
  const configured = Boolean(apiBase());
  const [healthResult, registryResult, architectureResult] = await Promise.all([
    getJson("/v1/agi-control/health"),
    getJson("/v1/agi-control/capabilities"),
    getJson("/v1/agi-control/intelligence/architecture"),
  ]);

  const health = healthResult.ok ? healthSchema.safeParse(healthResult.data) : null;
  const registry = registryResult.ok ? registrySchema.safeParse(registryResult.data) : null;
  const architecture = architectureResult.ok ? architectureSchema.safeParse(architectureResult.data) : null;

  const healthData = health?.success ? health.data : null;
  const registryData = registry?.success ? registry.data : null;
  const architectureData = architecture?.success ? architecture.data : null;

  const validCount =
    Number(Boolean(healthData)) +
    Number(Boolean(registryData)) +
    Number(Boolean(architectureData));
  const connectionState = validCount === 3 ? "CONNECTED" : validCount > 0 ? "PARTIAL" : "GATED";

  const capabilityRows = registryData
    ? registryData.capabilities.map((item) =>
        [
          item.key,
          "minimum mode: " + item.minimum_mode,
          item.approval_required ? "approval required" : "no additional approval",
          "side effects: " + item.side_effect_class,
          item.description,
        ].join("  |  "),
      ).join("\n")
    : "Capability registry unavailable. No capability count or capability state has been inferred.";

  const futureSlots = architectureData
    ? architectureData.future_compatibility_slots.join(" · ") +
      (architectureData.future_intelligence_currently_claimed_available
        ? " · availability claimed by source"
        : " · not currently claimed available")
    : "Future compatibility slots unavailable.";

  const sourceNote = connectionState === "CONNECTED"
    ? "Source: the existing EmpireOS /v1/agi-control read-only API. All three responses passed runtime schema validation. No task was executed and no external action was taken."
    : connectionState === "PARTIAL"
      ? "Partial backend connection. Only schema-validated fields are shown; missing fields remain unknown. No task was executed."
      : !configured
        ? "EmpireOS API base URL is not configured. Live state is unavailable; this screen does not substitute mock data or infer zero capabilities."
        : "EmpireOS AGI control API is unavailable or returned an invalid contract. Live state is unknown; no mock data is substituted.";

  return {
    connectionState,
    observedAt,
    authorityMode: healthData?.mode ?? "UNKNOWN",
    executionAuthority: healthData?.execution_authority ?? "UNKNOWN",
    humanLevelAgiClaim: healthData
      ? healthData.human_level_agi_claimed ? "Claimed" : "Not claimed"
      : "Unknown",
    asiClaim: healthData
      ? healthData.asi_claimed ? "Claimed" : "Not claimed"
      : "Unknown",
    currentEngines: architectureData?.current_execution_engines.join(" · ") ?? "Unavailable — not observed",
    futureSlots,
    capabilityCount: registryData ? String(registryData.capabilities.length) : "Unknown",
    capabilityRows,
    generationStatus:
      "The existing LLMGateway is the model-execution owner, but no authenticated, budget-governed ATHENA generation endpoint was located. OpenUI model-authored generation remains disabled; route preview does not call a model.",
    sourceNote,
  };
}

export async function previewAthenaRoute(goal: string): Promise<ApiResult<AthenaRouteProjection>> {
  const base = apiBase();
  if (!base) return { ok: false, reason: "api_base_not_configured" };

  try {
    const response = await fetch(base + "/v1/agi-control/intelligence/route/preview", {
      method: "POST",
      cache: "no-store",
      headers: { Accept: "application/json", "Content-Type": "application/json" },
      body: JSON.stringify({
        task: "reasoning",
        messages: [{ role: "user", content: goal }],
        stakes: "normal",
        require_reasoning: false,
        require_vision: false,
      }),
      signal: AbortSignal.timeout(5000),
    });
    if (!response.ok) {
      return { ok: false, reason: "agi_route_preview_http_" + response.status, status: response.status };
    }
    const parsed = routeSchema.safeParse(await response.json());
    if (!parsed.success) return { ok: false, reason: "agi_route_preview_invalid_contract" };
    return {
      ok: true,
      data: {
        task: parsed.data.task,
        engine: parsed.data.engine,
        intelligenceClass: parsed.data.intelligence_class,
        provider: parsed.data.provider ?? "Not reported",
        model: parsed.data.model ?? "Not reported",
        route: parsed.data.route,
        rationale: parsed.data.rationale,
        executionAuthority: parsed.data.execution_authority,
      },
    };
  } catch {
    return { ok: false, reason: "agi_route_preview_unreachable" };
  }
}