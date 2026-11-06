// History router (createBrowserRouter), Vite base "/". See src/router.tsx.
describe("routes", () => {
  it("shows the HomeView heading", () => {
    cy.visit("/");
    cy.get("h1").should("be.visible").and("have.text", "Rogue Play");
  });

  it("opens the dashboard route", () => {
    cy.visit("/dashboard");
    cy.location("pathname").should("eq", "/dashboard");
    cy.get("h1").should("be.visible").and("contain", "Dashboard");
  });
});
