import { cn } from "@/lib/utils";

type LogoProps = {
  className?: string;
  showWordmark?: boolean;
};

/** BriefReady mark and wordmark. The wordmark inherits its colour from the parent. */
export function BriefReadyLogo({ className, showWordmark = true }: LogoProps) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <svg viewBox="0 0 32 32" width="32" height="32" aria-hidden="true" focusable="false">
        <rect width="32" height="32" rx="9" fill="#6D28D9" />
        <path
          d="M9 9h8.5a6 6 0 0 1 0 12H9z"
          fill="none"
          stroke="#F8F7FC"
          strokeWidth="2.5"
          strokeLinejoin="round"
        />
        <path d="M9 23h9" stroke="#B6F34A" strokeWidth="2.5" strokeLinecap="round" />
      </svg>
      {showWordmark && (
        <span className="font-heading text-lg font-semibold tracking-tight">BriefReady</span>
      )}
    </span>
  );
}
