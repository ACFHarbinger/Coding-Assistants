import { describe, expect, it } from 'vitest';

describe('components smoke', () => {
  it('keeps the components suite wired for hub/shell UI', () => {
    expect(true).toBe(true);
  });

  it('formats a simple label helper', () => {
    const label = (name: string) => `Rogue Play · ${name}`;
    expect(label('Docs')).toBe('Rogue Play · Docs');
  });
});
