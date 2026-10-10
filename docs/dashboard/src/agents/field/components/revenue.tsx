"use client";

import { useMemo, useState } from "react";
import { Slider } from "@/components/ui/slider";

const presets = [
  { id: "quiet", label: "Quiet", units: 2000, blurb: "Near the genre’s median outcome." },
  { id: "noticed", label: "Noticed", units: 40000, blurb: "About 1,000 reviews, the old 30–50× heuristic." },
  { id: "hit", label: "Hit", units: 250000, blurb: "A real success. Not the plan you budget against." },
];

function money(value: number) {
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(value);
}

export function Revenue() {
  const [units, setUnits] = useState(40000);
  const [price, setPrice] = useState(19.99);
  const [realization, setRealization] = useState(60);
  const [cut, setCut] = useState(30);
  const [people, setPeople] = useState(1);
  const [months, setMonths] = useState(20);
  const [attach, setAttach] = useState(8);
  const [cosmetic, setCosmetic] = useState(6.99);

  const result = useMemo(() => {
    const gross = units * price * (realization / 100);
    const net = gross * (1 - cut / 100);
    const extraGross = units * (attach / 100) * cosmetic * (realization / 100);
    const extraNet = extraGross * (1 - cut / 100);
    const perPerson = net / people / months;
    return { gross, net, extraNet, perPerson };
  }, [units, price, realization, cut, people, months, attach, cosmetic]);

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
      <div className="space-y-6 rounded-2xl border border-border bg-card p-5 md:p-6">
        <div className="flex flex-wrap gap-2">
          {presets.map((preset) => (
            <button
              key={preset.id}
              type="button"
              onClick={() => setUnits(preset.units)}
              className={`rounded-full border px-3 py-1.5 text-sm ${
                units === preset.units
                  ? "border-primary bg-primary text-primary-foreground"
                  : "border-border hover:bg-muted"
              }`}
            >
              {preset.label}
            </button>
          ))}
        </div>
        <Control
          label="Copies of the base game"
          value={units.toLocaleString("en-US")}
          min={500}
          max={1000000}
          step={500}
          current={units}
          onChange={setUnits}
        />
        <Control
          label="List price"
          value={`$${price.toFixed(2)}`}
          min={4.99}
          max={29.99}
          step={1}
          current={price}
          onChange={setPrice}
        />
        <Control
          label="Realization of list price"
          value={`${realization}%`}
          hint="Discounts, regional prices, and refunds, before the store cut."
          min={40}
          max={85}
          step={1}
          current={realization}
          onChange={setRealization}
        />
        <Control
          label="Store cut"
          value={`${cut}%`}
          hint="Steam’s standard cut is 30%. itch.io’s default share is 10%."
          min={0}
          max={30}
          step={1}
          current={cut}
          onChange={setCut}
        />
        <div className="grid gap-6 sm:grid-cols-2">
          <Control
            label="People sharing the net"
            value={String(people)}
            min={1}
            max={3}
            step={1}
            current={people}
            onChange={setPeople}
          />
          <Control
            label="Months of production"
            value={String(months)}
            min={12}
            max={30}
            step={1}
            current={months}
            onChange={setMonths}
          />
        </div>
        <div className="grid gap-6 border-t border-border pt-5 sm:grid-cols-2">
          <Control
            label="Cosmetic attach"
            value={`${attach}%`}
            hint="A cautious side line. Monster Train 2’s gameplay DLC peaked above 21% attach. Wardrobe packs usually do worse."
            min={0}
            max={25}
            step={1}
            current={attach}
            onChange={setAttach}
          />
          <Control
            label="Cosmetic price"
            value={`$${cosmetic.toFixed(2)}`}
            min={1.99}
            max={14.99}
            step={1}
            current={cosmetic}
            onChange={setCosmetic}
          />
        </div>
      </div>

      <aside className="h-fit rounded-2xl border border-primary/40 bg-[oklch(0.24_0.03_40)] p-5 lg:sticky lg:top-24">
        <p className="font-mono text-[11px] tracking-[0.16em] text-primary uppercase">
          Illustrative net
        </p>
        <p className="mt-3 font-display text-4xl font-medium tracking-tight">
          {money(result.net)}
        </p>
        <p className="mt-1 text-sm text-muted-foreground">
          from the base game, after the store cut
        </p>
        <dl className="mt-6 space-y-3 text-sm">
          <Row label="Gross before the cut" value={money(result.gross)} />
          <Row label="Cosmetic side line" value={money(result.extraNet)} />
          <Row
            label="Base game, per person / month"
            value={money(result.perPerson)}
          />
        </dl>
        <p className="mt-5 text-xs leading-relaxed text-muted-foreground">
          This is arithmetic on your assumptions, not a forecast. It ignores
          taxes, contractors, engine licenses, refunds beyond the realization
          slider, and the fact that an adult pack sold off Steam reaches fewer
          buyers than the base game. Budget the studio against Quiet and
          Noticed. Let Hit be a surprise.
        </p>
      </aside>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-baseline justify-between gap-4 border-b border-border/70 pb-2">
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="font-mono text-xs">{value}</dd>
    </div>
  );
}

function Control({
  label,
  value,
  hint,
  min,
  max,
  step,
  current,
  onChange,
}: {
  label: string;
  value: string;
  hint?: string;
  min: number;
  max: number;
  step: number;
  current: number;
  onChange: (value: number) => void;
}) {
  return (
    <label className="block">
      <span className="flex items-baseline justify-between gap-3">
        <span className="text-sm">{label}</span>
        <span className="font-mono text-xs text-[oklch(0.84_0.11_85)]">{value}</span>
      </span>
      <Slider
        className="mt-3"
        min={min}
        max={max}
        step={step}
        value={[current]}
        onValueChange={(next) => onChange(next[0] ?? min)}
      />
      {hint ? (
        <span className="mt-2 block text-xs leading-relaxed text-muted-foreground">
          {hint}
        </span>
      ) : null}
    </label>
  );
}
