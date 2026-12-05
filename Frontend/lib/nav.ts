export const NAV_ITEMS = [
  { label: "Home", href: "#home", id: "home" },
  { label: "How It Works", href: "#how-it-works", id: "how-it-works" },
  { label: "Features", href: "#features", id: "features" },
  { label: "Live Demo", href: "#demo", id: "demo" },
] as const;

export const NAV_SECTION_IDS: string[] = NAV_ITEMS.map((item) => item.id);
