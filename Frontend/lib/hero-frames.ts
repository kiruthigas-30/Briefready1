export const HERO_FRAME_COUNT = 39;
export const HERO_MAX_FRAME_INDEX = HERO_FRAME_COUNT - 1;

/**
 * Exact filenames discovered in Frontend/Background/ in numerical sequence
 * (_000.jpg through _038.jpg, all 1920x1080 JPEG).
 */
export const HERO_FRAME_FILENAMES: readonly string[] = Array.from(
  { length: HERO_FRAME_COUNT },
  (_, index) => {
    const padded = String(index).padStart(3, "0");
    return `Camera_entering_magical_garden_d\u2026_dac2f41f_1080p_${padded}.jpg`;
  },
);

export const HERO_FRAME_URLS: readonly string[] = HERO_FRAME_FILENAMES.map(
  (filename) => `/background/${encodeURIComponent(filename)}`,
);

export const HERO_FRAME_FILENAME_SET = new Set<string>(HERO_FRAME_FILENAMES);
