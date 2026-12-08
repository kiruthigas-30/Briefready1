import { readFile, stat } from "node:fs/promises";
import path from "node:path";
import { NextResponse } from "next/server";
import { HERO_FRAME_FILENAME_SET } from "@/lib/hero-frames";

export const runtime = "nodejs";

const BACKGROUND_DIR = path.join(process.cwd(), "Background");

export async function GET(
  request: Request,
  context: { params: Promise<{ filename: string }> },
) {
  const { filename: rawFilename } = await context.params;
  const filename = HERO_FRAME_FILENAME_SET.has(rawFilename)
    ? rawFilename
    : decodeURIComponent(rawFilename);

  if (!HERO_FRAME_FILENAME_SET.has(filename)) {
    return new NextResponse("Not found", { status: 404 });
  }

  try {
    const filePath = path.join(BACKGROUND_DIR, filename);
    const info = await stat(filePath);
    const etag = `W/"${info.size}-${Math.floor(info.mtimeMs)}"`;
    const headers = {
      "Content-Type": "image/jpeg",
      "Cache-Control": "public, max-age=31536000, immutable",
      ETag: etag,
    };

    if (request.headers.get("if-none-match") === etag) {
      return new NextResponse(null, { status: 304, headers });
    }

    const buffer = await readFile(filePath);
    return new NextResponse(buffer, {
      status: 200,
      headers,
    });
  } catch {
    return new NextResponse("Not found", { status: 404 });
  }
}
