import { buildRss } from "@/lib/rss";
import { absoluteUrl, siteConfig } from "@/lib/site";
import { getPublicDbClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

const WINDOW_DAYS = 30;

/** The newest roles as RSS, for people who follow boards in a feed reader. */
export async function GET() {
  const { data, error } = await getPublicDbClient().rpc("search_jobs", {
    p_limit: 100,
    p_published_after: new Date(Date.now() - WINDOW_DAYS * 24 * 60 * 60 * 1000).toISOString(),
  });
  if (error) {
    console.error("[feed.xml] search_jobs failed", error);
    return new Response("Feed unavailable", { status: 503, headers: { "Cache-Control": "no-store" } });
  }

  const body = buildRss({
    title: `${siteConfig.name} — ${siteConfig.tagline}`,
    description: siteConfig.description,
    siteUrl: siteConfig.url.toString(),
    feedUrl: absoluteUrl("/feed.xml"),
    jobs: data,
  });
  return new Response(body, {
    headers: { "Content-Type": "application/rss+xml; charset=utf-8", "Cache-Control": "public, max-age=0, s-maxage=900" },
  });
}
