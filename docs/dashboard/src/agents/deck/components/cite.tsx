import Link from "next/link";

export function Cite({ id }: { id: string }) {
  return (
    <Link
      href={`/sources#${id}`}
      className="ml-0.5 align-super font-mono text-[0.65rem] text-primary hover:underline"
    >
      {id}
    </Link>
  );
}
