import { readFile } from "node:fs/promises";
import path from "node:path";
import { NextResponse } from "next/server";
import { HERO_FRAME_FILENAME_SET } from "@/lib/hero-frames";

export const runtime = "nodejs";

const BACKGROUND_DIR = path.join(process.cwd(), "Background");

export async function GET(
  _request: Request,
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
    const buffer = await readFile(filePath);
    return new NextResponse(buffer, {
      status: 200,
      headers: {
        "Content-Type": "image/jpeg",
        "Cache-Control": "public, max-age=31536000, immutable",
      },
    });
  } catch {
    return new NextResponse("Not found", { status: 404 });
  }
}
