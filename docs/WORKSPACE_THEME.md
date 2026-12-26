# Stage 2 workspace theme

The dashboard and application shell share the landing palette and self-hosted fonts. Workspace styles scope the navy surfaces, controls, focus states, tables, dialogs and tooltips to the workspace. The same scouting routes and layouts continue to use their existing components.

The dashboard uses the existing catalogue query, shared with the landing page, to count distinct player and club IDs and group club-season profiles by competition. Season, provider and release labels come from the same profiles. The shortlist card reads the existing shortlist query and opens that route even when the count is zero. The competition chart uses a shared zero-based scale and displays each exact profile count in text.

The existing API exposes paginated profiles and a club directory, but does not expose all the summary counts in a single response. This stage reuses the already established dashboard catalogue load. A dedicated read-only aggregation endpoint would reduce cold-load requests and would require separate approval.

The dashboard uses only a decorative vector pitch. The landing stadium stays outside the workspace route. Sidebar transitions, chart entrances and initial count-up effects respect reduced motion.
