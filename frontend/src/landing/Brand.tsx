export function Brand({ compact = false, hero = false }: { compact?: boolean; hero?: boolean }) {
  if (hero) return <span className="landing-brand landing-brand-hero">
    <img src="/scoutiq-wordmark.svg" alt="ScoutIQ Football Intelligence" width="265" height="58" />
  </span>
  return <span className="landing-brand">
    <img src="/scoutiq-mark.svg" alt="" width="56" height="36" />
    {!compact && <span>Scout<span>IQ</span></span>}
  </span>
}
