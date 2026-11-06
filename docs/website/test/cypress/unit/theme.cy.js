// ThemeToggle's accessible name is `Switch to ${opposite} mode`.
describe("theme control", () => {
  it("toggles document.documentElement data-theme", () => {
    cy.visit("/");
    cy.get('button[aria-label^="Switch to "][aria-label$=" mode"]').as("toggle");
    cy.get("html")
      .invoke("attr", "data-theme")
      .then((theme) => {
        const next = theme === "light" ? "dark" : "light";
        cy.get("@toggle").should("have.attr", "aria-label", `Switch to ${next} mode`);
        cy.get("@toggle").click();
        cy.get("html").should("have.attr", "data-theme", next);
      });
  });
});
