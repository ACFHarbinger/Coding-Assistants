export function PageIntro({
  kicker,
  title,
  lede,
}: {
  kicker: string;
  title: string;
  lede: string;
}) {
  return (
    <header className="mb-10 max-w-3xl">
      <p className="font-mono text-[0.7rem] tracking-[0.2em] text-primary uppercase">
        {kicker}
      </p>
      <h1 className="mt-2 text-4xl leading-[1.05] text-balance sm:text-5xl">
        {title}
      </h1>
      <p className="mt-4 text-lg leading-relaxed text-muted-foreground">{lede}</p>
    </header>
  );
}
