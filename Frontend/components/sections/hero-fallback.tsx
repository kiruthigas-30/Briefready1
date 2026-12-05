/**
 * CSS-only doorway-to-garden scene. Used as the base layer under the hero video,
 * and as the full hero when no video file is available. Shows a warm lantern
 * doorway at the front, opening onto a sunset garden.
 */
export function DoorwayFallback() {
  return (
    <div className="absolute inset-0" aria-hidden="true">
      <div className="absolute inset-0 bg-[linear-gradient(180deg,#160B2C_0%,#4C1D95_34%,#C2410C_68%,#365314_100%)]" />
      <div className="absolute inset-x-0 bottom-0 h-2/5 bg-gradient-to-t from-[#14532d]/90 to-transparent" />
      <div className="absolute left-1/2 top-[14%] h-[66%] w-[min(58vw,20rem)] -translate-x-1/2 rounded-t-[999px] border-[14px] border-[#2B1A10] bg-[radial-gradient(circle_at_50%_42%,#FDE68A_0%,#B45309_34%,#1C0F07_78%)] shadow-[0_0_140px_36px_rgba(253,230,138,0.28)]" />
      <div className="absolute left-1/2 top-[52%] h-16 w-16 -translate-x-1/2 rounded-full bg-[radial-gradient(circle,#FEF3C7_0%,rgba(251,191,36,0.4)_45%,transparent_70%)] blur-sm" />
      <div className="absolute inset-x-[-10%] bottom-[18%] h-24 rounded-[50%] bg-[radial-gradient(ellipse,rgba(253,230,138,0.45),transparent_70%)] blur-xl" />
    </div>
  );
}
