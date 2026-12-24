// Same-origin proxy: the browser never needs the API's address, and the key is not stored here.
const api = () => process.env.RAEBURNAI_API_URL || 'http://executive-api:8000';

export async function POST(request: Request) {
  const body = await request.text();
  if (body.length > 100_000) return Response.json({ detail: 'Request too large' }, { status: 413 });
  try {
    const response = await fetch(`${api()}/v1/briefings/daily`, {
      method: 'POST',
      headers: { 'content-type': 'application/json', 'x-api-key': request.headers.get('x-api-key') ?? '' },
      body,
      cache: 'no-store',
      signal: AbortSignal.timeout(150_000)
    });
    return new Response(await response.text(), {
      status: response.status,
      headers: { 'content-type': 'application/json', 'cache-control': 'no-store' }
    });
  } catch {
    return Response.json({ detail: 'The briefing service is unavailable' }, { status: 502 });
  }
}
