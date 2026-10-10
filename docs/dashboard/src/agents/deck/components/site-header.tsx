"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Mark } from "@/components/mark";
import { cn } from "cn";

const links = [
  { href: "/", label: "Atlas" },
  { href: "/market", label: "Market" },
  { href: "/avenues", label: "Avenues" },
  { href: "/craft", label: "Craft" },
  { href: "/systems", label: "Systems" },
  { href: "/roadmap", label: "Roadmap" },
  { href: "/risks", label: "Risks" },
  { href: "/sources", label: "Sources" },
];

export function SiteHeader() {
  const pathname = usePathname();

  return (
    <header className="sticky top-0 z-40 border-b border-border/80 bg-background/90 backdrop-blur-md">
      <div className="mx-auto flex h-14 max-w-6xl items-center gap-4 px-4 sm:px-6">
        <Link href="/" className="flex items-center gap-2 text-foreground">
          <Mark className="size-7 text-primary" />
          <span className="font-heading text-lg leading-none">Deckwright</span>
        </Link>
        <nav className="flex flex-1 items-center gap-1 overflow-x-auto text-sm">
          {links.map((link) => {
            const active =
              link.href === "/"
                ? pathname === "/"
                : pathname.startsWith(link.href);
            return (
              <Link
                key={link.href}
                href={link.href}
                className={cn(
                  "shrink-0 rounded-md px-2.5 py-1 text-muted-foreground hover:bg-muted hover:text-foreground",
                  active && "bg-muted text-foreground",
                )}
              >
                {link.label}
              </Link>
            );
          })}
        </nav>
      </div>
    </header>
  );
}
