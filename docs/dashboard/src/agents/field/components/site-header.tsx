const links = [
  ["Market", "#market"],
  ["Avenues", "#avenues"],
  ["Stores", "#distribution"],
  ["Stack", "#stack"],
  ["Systems", "#systems"],
  ["Art", "#art"],
  ["Roadmap", "#roadmap"],
  ["Money", "#money"],
  ["Risks", "#risks"],
  ["Sources", "#sources"],
];

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-40 border-b border-border/80 bg-background/85 backdrop-blur-md">
      <div className="mx-auto flex max-w-6xl items-center gap-4 px-5 py-3 md:px-8">
        <a href="#top" className="shrink-0 leading-tight">
          <span className="block font-mono text-[10px] tracking-[0.22em] text-primary uppercase">
            Field plan
          </span>
          <span className="font-display text-sm font-medium">Deckbuilder</span>
        </a>
        <nav className="flex flex-1 gap-1 overflow-x-auto text-sm [scrollbar-width:none]">
          {links.map(([label, href]) => (
            <a
              key={href}
              href={href}
              className="shrink-0 rounded-md px-2.5 py-1 text-muted-foreground hover:bg-muted hover:text-foreground"
            >
              {label}
            </a>
          ))}
        </nav>
      </div>
    </header>
  );
}
