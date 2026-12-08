// Predefined sample data for the public frontend demo. No backend or AI calls.

export type Classification = "confirmed" | "unclear" | "missing" | "assumption";

export type Requirement = {
  id: string;
  title: string;
  category: string;
  classification: Classification;
  /** Exact phrase in the client request this item is linked to, or null if none exists. */
  highlight: string | null;
  explanation: string;
  evidence: string;
};

export type ClarificationQuestion = {
  id: string;
  text: string;
  requirementId: string;
  sampleAnswer: string;
};

export const SAMPLE_CLIENT_REQUEST =
  "I need an e-commerce website for my clothing brand. Customers should be able to register, browse products and make payments. It should be mobile-friendly. I need it ASAP.";

export const REQUIREMENTS: Requirement[] = [
  {
    id: "req-registration",
    title: "User registration",
    category: "Functional",
    classification: "confirmed",
    highlight: "register",
    explanation:
      "The client explicitly wants customers to create accounts, so account registration is a confirmed functional requirement.",
    evidence: 'Source: "Customers should be able to register".',
  },
  {
    id: "req-browsing",
    title: "Product browsing",
    category: "Functional",
    classification: "confirmed",
    highlight: "browse products",
    explanation:
      "Customers must be able to view the product catalogue. The request states this directly.",
    evidence: 'Source: "...browse products...".',
  },
  {
    id: "req-payments",
    title: "Payment functionality",
    category: "Functional",
    classification: "confirmed",
    highlight: "make payments",
    explanation:
      "Customers are expected to complete purchases online, which makes checkout a confirmed capability.",
    evidence: 'Source: "...make payments".',
  },
  {
    id: "req-mobile",
    title: "Mobile-friendly experience",
    category: "Non-functional",
    classification: "confirmed",
    highlight: "mobile-friendly",
    explanation:
      "Responsive behaviour on phones is a stated requirement and should shape layout decisions from the start.",
    evidence: 'Source: "It should be mobile-friendly."',
  },
  {
    id: "req-design",
    title: "Modern visual design expectations",
    category: "Design",
    classification: "unclear",
    highlight: "clothing brand",
    explanation:
      "A clothing brand implies a visual identity, but the request gives no style direction, colours or reference sites, so 'modern' could mean very different things.",
    evidence: 'Only "for my clothing brand" is stated. No style references are provided.',
  },
  {
    id: "req-deadline",
    title: 'Delivery date ("ASAP")',
    category: "Timeline",
    classification: "unclear",
    highlight: "ASAP",
    explanation:
      "Urgency is expressed, but ASAP has no calendar date, so it cannot be planned or committed to.",
    evidence: 'Source: "I need it ASAP."',
  },
  {
    id: "req-provider",
    title: "Preferred payment provider",
    category: "Integration",
    classification: "missing",
    highlight: "make payments",
    explanation:
      "Payments are required, but no gateway is named. The choice affects integration effort, fees and supported payment methods.",
    evidence: "No payment provider is mentioned anywhere in the request.",
  },
  {
    id: "req-budget",
    title: "Project budget",
    category: "Commercial",
    classification: "missing",
    highlight: null,
    explanation:
      "No budget or cost range is given, so scope trade-offs cannot be prioritised against cost.",
    evidence: "No budget is mentioned in the request.",
  },
];

export const CLARIFICATION_QUESTIONS: ClarificationQuestion[] = [
  {
    id: "q-payment",
    text: "Which payment gateway would you prefer?",
    requirementId: "req-provider",
    sampleAnswer: "We'd prefer Stripe, with card payments and UPI if possible.",
  },
  {
    id: "q-date",
    text: "What is your exact expected completion date?",
    requirementId: "req-deadline",
    sampleAnswer: "We'd like to launch by mid-February.",
  },
  {
    id: "q-design",
    text: "Do you have any preferred design references?",
    requirementId: "req-design",
    sampleAnswer:
      "Clean, minimal layouts similar to our Instagram feed. I'll share three reference sites.",
  },
];

export const PROJECT_BRIEF = {
  overview:
    "A mobile-friendly e-commerce website for a clothing brand, where customers register, browse products and pay online. The timeline is urgent but not yet fixed.",
  objectives: [
    "Launch an online store for the clothing brand.",
    "Let customers create accounts and complete purchases.",
    "Deliver a smooth shopping experience on mobile devices.",
  ],
  nonFunctional: [
    "Fully responsive layouts for phones, tablets and desktops.",
    "Secure handling of customer accounts and payment data.",
  ],
  deliverables: [
    "Responsive storefront with a product catalogue.",
    "Customer registration and sign-in.",
    "Checkout and payment integration.",
    "Handover documentation and deployment.",
  ],
  acceptanceCriteria: [
    "A customer can register, browse and complete a payment on a phone.",
    "The payment provider is confirmed in writing before integration begins.",
    "The delivery date is agreed and recorded in the brief.",
  ],
};
