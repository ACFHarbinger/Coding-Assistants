// Shim for `next/navigation` (usePathname) used by Deckwright's header.
import { useRoute } from "../shell/router";

export function usePathname(): string {
  const { path } = useRoute();
  const rest = path.replace(/^\/deckwright/, "");
  return rest === "" ? "/" : rest;
}
