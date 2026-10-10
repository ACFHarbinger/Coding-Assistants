// Shim for `next/link` used by the Deckwright (bc-d207fbce) pages.
// Deckwright routes like "/market" or "/sources#sts2" become hash routes "#/deckwright/market".
import type { AnchorHTMLAttributes, ReactNode } from "react";

export function deckHref(href: string): string {
  if (/^(https?:|mailto:|#)/.test(href)) return href;
  if (href.startsWith("/")) {
    const [path, anchor] = href.split("#");
    return `#/deckwright${path === "/" ? "" : path}${anchor ? `#${anchor}` : ""}`;
  }
  return href;
}

type Props = Omit<AnchorHTMLAttributes<HTMLAnchorElement>, "href"> & {
  href: string | { pathname?: string };
  children?: ReactNode;
  prefetch?: boolean;
};

export default function Link({ href, prefetch: _prefetch, ...rest }: Props) {
  const raw = typeof href === "string" ? href : href.pathname ?? "/";
  return <a href={deckHref(raw)} {...rest} />;
}
