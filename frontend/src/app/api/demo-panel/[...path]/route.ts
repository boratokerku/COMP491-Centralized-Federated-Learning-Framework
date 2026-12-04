import { guard } from "@/lib/api";

/**
 * Proxy to the demo panel (deploy/demo/panel.py), which runs on the presenting machine and
 * drives Docker and the client sites there. Only signed-in users reach it, only these paths are
 * forwarded, and the panel's address comes from the server's environment, never the request.
 */
const PANEL_URL = process.env.DEMO_PANEL_URL ?? "http://127.0.0.1:8765";

const ALLOWED = [
  /^(info|status|logs|logs\/clear)$/,
  /^demo\/demo_[a-z0-9_]+\.yaml$/,
  /^run\/demo_[a-z0-9_]+\.yaml$/,
  /^compare\/(tabular|text)$/,
  /^clients\/demo_[a-z0-9_]+\.yaml\/\d{1,2}\/(start|stop)$/,
  /^server\/(up|build)$/,
  /^report\/[0-9a-f-]{36}$/,
  /^stop$/,
];

async function forward(req: Request, ctx: RouteContext<"/api/demo-panel/[...path]">) {
  const denied = await guard();
  if (denied) return denied;
  const path = (await ctx.params).path.join("/");
  if (!ALLOWED.some((re) => re.test(path))) {
    return Response.json({ error: "unknown panel command" }, { status: 404 });
  }
  const query = new URL(req.url).searchParams.get("after");
  const url = `${PANEL_URL}/api/${path}${query && /^\d+$/.test(query) ? `?after=${query}` : ""}`;
  try {
    const res = await fetch(url, {
      method: req.method,
      headers: { "X-CFL-Panel": "1" },
      cache: "no-store",
      signal: AbortSignal.timeout(15000),
    });
    return new Response(await res.text(), {
      status: res.status,
      headers: { "Content-Type": res.headers.get("Content-Type") ?? "application/json" },
    });
  } catch {
    return Response.json({ error: "panel_offline" }, { status: 503 });
  }
}

export const GET = forward;
export const POST = forward;
