import { cn } from "cn";

export function Section({
  id,
  index,
  kicker,
  title,
  lede,
  children,
  className,
}: {
  id: string;
  index: string;
  kicker: string;
  title: string;
  lede: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <section
      id={id}
      className={cn("scroll-mt-24 border-t border-border py-16 md:py-24", className)}
    >
      <div className="mx-auto grid max-w-6xl gap-6 px-5 md:grid-cols-[9.5rem_minmax(0,1fr)] md:gap-10 md:px-8">
        <p className="font-mono text-[11px] tracking-[0.22em] text-primary uppercase">
          {index}
          <span className="mt-1 block tracking-[0.16em] text-muted-foreground">
            {kicker}
          </span>
        </p>
        <div className="min-w-0">
          <h2 className="font-display text-[2rem] leading-[1.05] font-medium tracking-tight text-balance md:text-5xl">
            {title}
          </h2>
          <p className="mt-4 max-w-2xl text-base leading-relaxed text-muted-foreground md:text-lg">
            {lede}
          </p>
          <div className="mt-10">{children}</div>
        </div>
      </div>
    </section>
  );
}
