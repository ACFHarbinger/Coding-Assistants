import type { Meta, StoryObj } from "@storybook/react-vite";
import ThemeToggle from "../src/frameworks/react/components/ThemeToggle";
import ReduxProvider from "../src/libraries/redux/store/ReduxProvider";

const meta = {
  title: "Chrome/ThemeToggle",
  component: ThemeToggle,
  decorators: [
    (Story) => (
      <ReduxProvider>
        <Story />
      </ReduxProvider>
    ),
  ],
} satisfies Meta<typeof ThemeToggle>;

export default meta;

type Story = StoryObj<typeof meta>;

/** Light/dark switch. Theme state lives in the docs Redux store. */
export const Default: Story = {};
