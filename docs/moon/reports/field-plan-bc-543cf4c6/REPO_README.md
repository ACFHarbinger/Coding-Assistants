# Field plan: anime roguelike deckbuilder

A research brief for a team of one to three people planning an anime-style roguelike deckbuilder, desktop first, with an optional adult cosmetic edition kept off the stores that ban it.

The site compares commercial avenues, storefront rules, engines, a simulation-first use of optimization and machine learning, and an art practice where generative tools work inside drawings you can still correct. Figures are dated October 2026 and cited on the sources panel. Estimates are labeled as estimates. Nothing in the plan is legal or financial advice.

## Run it

```bash
npm install
npm run dev
```

The dev script serves the Next.js app. This repository’s local note uses port 43123:

```bash
npm run dev -- --port 43123
```

Open [http://127.0.0.1:43123](http://127.0.0.1:43123).

## The default the site argues for

Sell a premium, all-ages game on Steam at about $18–$20, built in Godot 4 with a single C# rules assembly that both the client and a balance lab can call. Use search and optimization for seed fairness, combo detection, and a post-run counterfactual. Learn to draw in Krita for months before letting a Krita or Blender MCP paint inside your lines. Ship one character. Port a SFW build to mobile later. If you still want adult costumes, ship them as a separate build on a store whose payment processor allows them.

## Scripts

- `npm run dev` — development server
- `npm run build` — production build
- `npm run lint` — ESLint
