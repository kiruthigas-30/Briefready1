"use client";

import { gsap } from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";

// Central GSAP registration. All scroll-driven animation imports go through here
// so the plugin is registered exactly once.
gsap.registerPlugin(ScrollTrigger);

export { gsap, ScrollTrigger };
