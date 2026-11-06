import { defineConfig } from "cypress";

export default defineConfig({
  e2e: {
    baseUrl: process.env.CYPRESS_BASE_URL || "http://localhost:5173",
    supportFile: false,
    specPattern: [
      "test/cypress/e2e/**/*.cy.js",
      "test/cypress/integration/**/*.cy.js",
      "test/cypress/smoke/**/*.cy.js",
      "test/cypress/guard/**/*.cy.js",
      "test/cypress/unit/**/*.cy.js",
    ],
    video: false,
  },
});
