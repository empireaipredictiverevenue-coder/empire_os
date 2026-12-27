# Empire Search Command Centre

Phase 5 frontend for governed Search Intelligence.

## Authority

- Read-only/recommendation surface.
- No content publishing.
- No sitemap or index submission.
- No redirect, robots or canonical mutation.
- No production credentials in the browser.

The app reads the EmpireOS `/v1/search/*` contract from the server-only `EMPIRE_SEARCH_API_BASE_URL` environment variable. If the API or canonical repository is unavailable, the UI shows a gated/unknown state instead of fabricated zero metrics.

## Local validation

```bash
npm run lint
npm run build
```

Copy `.env.example` to a local ignored env file only when an approved Search API endpoint is available.

## ATHENA Workbench

The `/athena` route is the read-only ATHENA cognitive workbench. It uses Thesys OpenUI Lang with a locally defined, allowlisted Empire AI component library. The server reads the existing EmpireOS `/v1/agi-control` contracts; the browser never receives the EmpireOS API base URL.

Set the server-only `EMPIRE_API_BASE_URL` or `EMPIRE_SEARCH_API_BASE_URL` to the existing EmpireOS API. The workbench displays a gated/unknown state when the API is missing or invalid. The route-preview action calls only `/v1/agi-control/intelligence/route/preview` and is non-executing. No model-generation stream, task execution or external action is implied.

OpenUI dependencies are pinned in the lockfile. Do not add OpenUI Cloud/Gateway or a separate model provider as a required runtime dependency.