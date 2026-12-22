# UI redesign spec: "Park signboard" with Moss and clay palette

Mockup (open the "A. Park signboard" tab, pick "Moss and clay"):
https://claude.ai/artifact/XyVzaDX8U8hyfmWmeYpHYB

Scope: restyle templates/*.html and add one static stylesheet and one script.
Do NOT change app.py routes, forms, database or Flask-Login/CSRF behaviour.
Keep Bootstrap 5 and Chart.js; override with our own CSS.

## Colours (CSS variables in static/site.css)
--d   #2f3e2a  dark moss (navbar, hero, dark chart panel)
--m   #6b8f4e  moss (bars, hills, chart fills)
--y   #e0702f  clay orange (accent: buttons, stat-post edge, chart line)
--bg  #f4f5ee  page background
--ink #1d2619  text
--lt  #d4ddc9  light text on dark
--mu  #55614d  muted text
--ln  #dde2d2  card shadow/lines
--ln2 #e7eadf  table row lines
--tr  #222d1f  tree silhouettes

## Type
Overpass (Google Fonts), weights 400/600/800/900, for everything.
Hero headline 900 weight, clamp(28px, 4vw, 46px), line-height 1.02.

## Layout
- Navbar: dark moss, bold brand with a small tree icon, links, clay "Add record" button (logged in only).
- Dashboard hero: dark moss band with a headline showing total items collected
  (e.g. "60 pieces of rubbish out of our park so far") and a one-line subtitle,
  ending in an SVG hills divider (moss hills, tree silhouettes).
- Four stat "posts": white, 8px clay left border, small label, 28px 900 number.
- Charts: bars in --m; cleanliness line chart on a dark moss panel with a clay line.
- Records table: thin rules, 3px dark header underline, numbers right-aligned.
- Waste guide, About, Login, Add/Edit record, Photos: same navbar/colours, cards with soft shadow, no heavy borders.
- Mobile first: nothing may scroll sideways at 360px; table scrolls inside its own wrapper.

## Motion (static/site.js, ~40 lines, no libraries)
- Count-up of the stat numbers on load (about 1.1 s, ease-out).
- Chart.js animation on (about 900 ms) instead of animation:false.
- Cards fade/slide in once when scrolled into view (IntersectionObserver).
- Hover: stat posts lift 3px; table rows highlight.
- Everything must switch off under prefers-reduced-motion: reduce.

## Done when
- All pages render, forms still work, tests/smoke check pass.
- Lighthouse accessibility: contrast OK, visible focus rings, 44px tap targets.
