import { NextRequest, NextResponse } from "next/server";
import { z } from "zod/v4";
import { previewAthenaRoute } from "@/lib/athena-api";

const requestSchema = z.object({
  goal: z.string().trim().min(3).max(2000),
});

export async function POST(request: NextRequest) {
  const origin = request.headers.get("origin");
  const host = request.headers.get("host");

  if (!origin || !host) {
    return NextResponse.json({ error: "same_origin_request_required" }, { status: 403 });
  }

  try {
    if (new URL(origin).host !== host) {
      return NextResponse.json({ error: "cross_origin_request_rejected" }, { status: 403 });
    }
  } catch {
    return NextResponse.json({ error: "invalid_origin" }, { status: 403 });
  }

  const contentLength = Number(request.headers.get("content-length") ?? "0");
  if (Number.isFinite(contentLength) && contentLength > 8192) {
    return NextResponse.json({ error: "request_too_large" }, { status: 413 });
  }

  const rawBody = await request.text();
  if (rawBody.length > 8192) {
    return NextResponse.json({ error: "request_too_large" }, { status: 413 });
  }
  const body = (() => { try { return JSON.parse(rawBody); } catch { return null; } })();
  const parsed = requestSchema.safeParse(body);
  if (!parsed.success) {
    return NextResponse.json({ error: "invalid_goal" }, { status: 400 });
  }

  const result = await previewAthenaRoute(parsed.data.goal);
  if (!result.ok) {
    return NextResponse.json(
      { error: result.reason, executionPerformed: false },
      { status: result.status ?? 503, headers: { "Cache-Control": "no-store" } },
    );
  }

  return NextResponse.json(
    {
      data: result.data,
      executionPerformed: false,
      executionAuthority: "none",
      mode: "OBSERVE",
    },
    { headers: { "Cache-Control": "no-store" } },
  );
}