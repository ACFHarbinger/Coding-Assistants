import Link from "next/link";
import { buttonVariants } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="max-w-xl">
      <p className="font-mono text-xs tracking-wider text-primary uppercase">
        Missing page
      </p>
      <h1 className="mt-2 text-4xl">That section is not in the atlas.</h1>
      <p className="mt-3 text-muted-foreground">
        The plan lives on the market, avenue, craft, systems, and roadmap pages.
      </p>
      <Link href="/" className={`${buttonVariants()} mt-6`}>
        Back to the atlas
      </Link>
    </div>
  );
}
