import { readFile, stat } from "node:fs/promises";
import path from "node:path";
import { NextResponse } from "next/server";

export const runtime = "nodejs";

const ARTWORK_PATH = path.join(
  process.cwd(),
  "blank page bg",
  "Vivid Impasto Botanical Garden.webp",
);

export async function GET(request: Request) {
  try {
    const info = await stat(ARTWORK_PATH);
    const etag = `W/"${info.size}-${Math.floor(info.mtimeMs)}"`;
    const headers = {
      "Content-Type": "image/webp",
      "Cache-Control": "public, max-age=31536000, immutable",
      ETag: etag,
    };

    if (request.headers.get("if-none-match") === etag) {
      return new NextResponse(null, { status: 304, headers });
    }

    const buffer = await readFile(ARTWORK_PATH);
    return new NextResponse(buffer, {
      status: 200,
      headers,
    });
  } catch {
    return new NextResponse("Not found", { status: 404 });
  }
}
