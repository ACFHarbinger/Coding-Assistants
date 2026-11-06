import type { StorybookConfig } from "@storybook/react-vite";

// Storybook surface for this site's React components, built standalone into
// public/storybook/ (see package.json's build-storybook / prebuild).
// Stories live in stories/*.stories.tsx (ThemeToggle is the first).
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
