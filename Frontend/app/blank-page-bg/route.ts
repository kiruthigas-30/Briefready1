import { readFile } from "node:fs/promises";
import path from "node:path";
import { NextResponse } from "next/server";

export const runtime = "nodejs";

const ARTWORK_PATH = path.join(
  process.cwd(),
  "blank page bg",
  "Vivid Impasto Botanical Garden.webp",
);

export async function GET() {
  try {
    const buffer = await readFile(ARTWORK_PATH);
    return new NextResponse(buffer, {
      status: 200,
      headers: {
        "Content-Type": "image/webp",
        "Cache-Control": "public, max-age=31536000, immutable",
      },
    });
  } catch {
    return new NextResponse("Not found", { status: 404 });
  }
}
