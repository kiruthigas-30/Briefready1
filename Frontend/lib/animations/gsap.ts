"use client";

import { gsap } from "gsap";
import { ScrollToPlugin } from "gsap/ScrollToPlugin";
import { ScrollTrigger } from "gsap/ScrollTrigger";

// Central GSAP registration. All scroll-driven animation imports go through here
// so the plugins are registered exactly once.
gsap.registerPlugin(ScrollTrigger, ScrollToPlugin);

export { gsap, ScrollToPlugin, ScrollTrigger };
