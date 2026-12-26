# Stage 1 landing experience

The public entry route is `/`. Its Features anchor is `/#features`. The original workspace starts at `/dashboard`; feature cards use the existing tool URLs so users can enter a tool directly.

The stadium is a lazy Three.js module with original procedural geometry. The pitch uses 105 by 68 model units. Stands use instanced seating, and generated light halos give a soft glow without post-processing. The fixed decorative canvas follows a scroll-driven camera path. It caps device pixel ratio, pauses in hidden tabs and releases render resources when the route is left. Reduced motion uses a static camera, and a CSS pitch appears when WebGL is unavailable. Tactical markers and passing paths are illustrative.

The landing page defers the existing catalogue query until near the analytics section. Historical profile previews and coverage counts use that response. When the API is unavailable the page displays an unavailable state and an explicitly illustrative tactical view.

The transparent SVG assets were redrawn from the supplied ScoutIQ logo. The full horizontal wordmark appears in the hero, and the pitch-and-graph symbol is reused for compact branding and the favicon. Three.js is MIT licensed. Inter and Space Grotesk are bundled locally from Fontsource under the SIL Open Font License 1.1. There are no imported stadium models, photographs, or third-party textures.
