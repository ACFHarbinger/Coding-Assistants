describe('navigation', () => {
  it('loads the home page and shows the Rogue Play brand', () => {
    cy.visit('/');
    cy.contains('Rogue Play').should('be.visible');
  });

  it('can open the documentation portal', () => {
    cy.visit('/');
    cy.contains('a', 'Documentation').click();
    cy.location('pathname').should('not.eq', '/');
  });
});
