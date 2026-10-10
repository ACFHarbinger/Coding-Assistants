import type { StorybookConfig } from "@storybook/react-vite";

// Storybook surface for this site's React components, built standalone into
// public/storybook/ (see package.json's build-storybook / prebuild) and
// linked from the site. There are no stories right now — add a
// `*.stories.tsx` under stories/ when a component worth documenting in
// isolation appears.
const config: StorybookConfig = {
  stories: ["../stories/**/*.stories.@(ts|tsx)"],
  framework: {
    name: "@storybook/react-vite",
    options: {},
  },
  addons: ["@storybook/addon-docs", "@storybook/addon-a11y"],
  viteFinal: async (viteConfig) => {
    viteConfig.base = process.env.SITE_BASE ? `${process.env.SITE_BASE}storybook/` : "/storybook/";
    return viteConfig;
  },
};

export default config;
