"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Slider } from "@/components/ui/slider";

const prices = [9.99, 14.99, 19.99, 24.99];

export function YieldSketch() {
  const [copies, setCopies] = useState(8000);
  const [price, setPrice] = useState(19.99);
  const gross = copies * price;
  const afterCut = gross * 0.7;

  return (
    <div className="rounded-xl bg-card p-5 ring-1 ring-foreground/10">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="font-mono text-[0.68rem] tracking-wider text-primary uppercase">
            Scratch pad
          </p>
          <p className="font-heading text-3xl tabular-nums">
            {usd(gross)}{" "}
            <span className="text-base font-sans text-muted-foreground">
              list-price gross
            </span>
          </p>
        </div>
        <p className="max-w-sm text-sm text-muted-foreground">
          About {usd(afterCut)} after a flat 30% platform fee. VAT, discounts,
          refunds, and regional prices come off that. This is arithmetic, not a
          forecast.
        </p>
      </div>
      <div className="mt-6">
        <div className="mb-2 flex justify-between text-sm">
          <span>Copies</span>
          <span className="font-mono tabular-nums">{copies.toLocaleString()}</span>
        </div>
        <Slider
          min={500}
          max={100000}
          step={500}
          value={[copies]}
          onValueChange={(value) => {
            const next = Array.isArray(value) ? value[0] : value;
            if (typeof next === "number") setCopies(next);
          }}
        />
      </div>
      <div className="mt-4 flex flex-wrap gap-2">
        {prices.map((option) => (
          <Button
            key={option}
            type="button"
            size="sm"
            variant={option === price ? "default" : "outline"}
            onClick={() => setPrice(option)}
          >
            ${option.toFixed(2)}
          </Button>
        ))}
      </div>
      <p className="mt-4 text-sm leading-relaxed text-muted-foreground">
        Eight thousand copies at $19.99 is about $160,000 gross and a bit over
        $110,000 after the platform fee, before the rest. That is a strong
        outcome for a new game from one to three people, and it is still not
        Slay the Spire 2. One thousand copies is a real launch that does not
        pay a salary. Plan the studio so the small number is survivable.
      </p>
    </div>
  );
}

function usd(value: number) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(value);
}
