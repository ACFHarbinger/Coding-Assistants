import type { Preview } from "@storybook/react-vite";
import "../src/styles/tailwind.css";
import "../src/styles/theme.css";
import "../src/frameworks/react/components/ThemeToggle.css";

const preview: Preview = {
  parameters: {
    controls: { matchers: { color: /(background|color)$/i, date: /Date$/i } },
    backgrounds: {
      default: "light",
      values: [
        { name: "light", value: "#ffffff" },
        { name: "dark", value: "#08090c" },
      ],
    },
  },
};

export default preview;
