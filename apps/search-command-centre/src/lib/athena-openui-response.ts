export type AthenaOverviewProjection = {
  connectionState: string;
  observedAt: string;
  authorityMode: string;
  executionAuthority: string;
  humanLevelAgiClaim: string;
  asiClaim: string;
  currentEngines: string;
  futureSlots: string;
  capabilityCount: string;
  capabilityRows: string;
  generationStatus: string;
  sourceNote: string;
};

export type AthenaRouteProjection = {
  task: string;
  engine: string;
  intelligenceClass: string;
  provider: string;
  model: string;
  route: string;
  rationale: string;
  executionAuthority: string;
};

function args(values: string[]): string {
  return values.map((value) => JSON.stringify(value)).join(", ");
}

export function buildAthenaOverviewResponse(data: AthenaOverviewProjection): string {
  return `root = AthenaOverview(${args([
    data.connectionState,
    data.observedAt,
    data.authorityMode,
    data.executionAuthority,
    data.humanLevelAgiClaim,
    data.asiClaim,
    data.currentEngines,
    data.futureSlots,
    data.capabilityCount,
    data.capabilityRows,
    data.generationStatus,
    data.sourceNote,
  ])})`;
}

export function buildAthenaRoutePreviewResponse(data: AthenaRouteProjection): string {
  return `root = RoutePreview(${args([
    data.task,
    data.engine,
    data.intelligenceClass,
    data.provider,
    data.model,
    data.route,
    data.rationale,
    data.executionAuthority,
  ])})`;
}