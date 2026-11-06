const BLOCKED = /\b(loli|lolita|shota|shotacon|underage|preteen|pre-teen|csam)\b/i;

describe("public copy", () => {
  it("does not render blocked terms on the home page", () => {
    cy.visit("/");
    cy.get("body").invoke("text").should("not.match", BLOCKED);
  });
});
