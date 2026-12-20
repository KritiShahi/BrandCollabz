"use client";

import {
  Bar, BarChart, CartesianGrid, ErrorBar, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { Empty, LoadError, Loading, PageHeader } from "@/components/states";
import { api, usingSampleData } from "@/lib/api";
import { STRATEGY_LABEL, percent } from "@/lib/format";
import { useResource } from "@/lib/use-resource";
import type { BanditAnalytics, EvaluationReport, PolicyResult } from "@/types";

const PRIMARY = "#7a3e8e";
const LIGHT = "#c3a3cd";
const axis = { stroke: "#6d5b73", fontSize: 12, tickLine: false, axisLine: false } as const;
const tooltip = {
  contentStyle: { borderRadius: 12, border: "1px solid #e6dcea", fontSize: 13 },
  formatter: (value: unknown) => (typeof value === "number" ? value.toFixed(2) : String(value)),
};

export function Insights() {
  const bandit = useResource("bandit", api.banditAnalytics);
  const evaluation = useResource("evaluation", api.evaluation);
  return (
    <>
      <PageHeader title="Insights">Which approaches work, and how the suggestions compare with simpler choices.</PageHeader>
      {usingSampleData && (
        <p role="note" className="mb-8 rounded-2xl bg-coral-wash p-4 text-sm">
          <strong className="text-coral-ink">These charts hold placeholder figures, not results.</strong> Every
          approach is set to the same value until a real simulation has run.
        </p>
      )}
      <div className="space-y-12">
        {bandit.state.status === "loading" && <Loading label="Loading approaches" />}
        {bandit.state.status === "error" && <LoadError message={bandit.state.message} onRetry={bandit.retry} />}
        {bandit.state.status === "ready" &&
          (bandit.state.data ? (
            <Approaches data={bandit.state.data} />
          ) : (
            <Empty title="No closed deals yet">Approaches are compared once deals have been agreed or declined.</Empty>
          ))}
        {evaluation.state.status === "loading" && <Loading label="Loading evaluation" />}
        {evaluation.state.status === "error" && (
          <LoadError message={evaluation.state.message} onRetry={evaluation.retry} />
        )}
        {evaluation.state.status === "ready" &&
          (evaluation.state.data ? (
            <Evaluation data={evaluation.state.data} />
          ) : (
            <Empty title="No evaluation yet">Run the bandit evaluation script to compare the three policies.</Empty>
          ))}
      </div>
    </>
  );
}

function Approaches({ data }: { data: BanditAnalytics }) {
  const strategies = data.strategies.map((s) => ({ ...s, name: STRATEGY_LABEL[s.strategy] }));
  const shift = data.shift.map((s) => ({ ...s, name: STRATEGY_LABEL[s.strategy] }));
  const source = data.simulated ? "simulated deals" : "closed deals";
  return (
    <section>
      <h2 className="text-2xl">Approaches</h2>
      <p className="mt-1 text-sm text-muted-foreground">
        {usingSampleData
          ? "Filled in once the strategy engine has learned from simulated deals."
          : `Learned from ${data.feedback_count} ${source}. Policy ${data.policy_version}.`}
      </p>
      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        <Chart title="How often each approach is chosen">
          <BarChart data={strategies} layout="vertical" margin={{ left: 0, right: 16 }}>
            <XAxis type="number" allowDecimals={false} {...axis} />
            <YAxis type="category" dataKey="name" width={150} {...axis} />
            <Tooltip {...tooltip} cursor={{ fill: "#f5f0f7" }} />
            <Bar isAnimationActive={false} dataKey="selections" name="Times chosen" fill={PRIMARY} radius={[0, 6, 6, 0]} barSize={18} />
          </BarChart>
        </Chart>
        <Chart title="Average reward over time" note="0 is no progress, 1 is the best possible deal">
          <LineChart data={data.reward_over_time} margin={{ left: -16, right: 16 }}>
            <CartesianGrid vertical={false} stroke="#e6dcea" />
            <XAxis dataKey="step" {...axis} />
            <YAxis domain={[0, 1]} {...axis} />
            <Tooltip {...tooltip} labelFormatter={(step) => `After ${step} deals`} />
            <Line isAnimationActive={false} dataKey="reward" name="Reward" stroke={PRIMARY} strokeWidth={2.5} dot={false} />
          </LineChart>
        </Chart>
        <Chart title="What learning changed" note="Expected reward. Light is before training, dark is after" wide>
          <BarChart data={shift} margin={{ left: -16, right: 8 }}>
            <CartesianGrid vertical={false} stroke="#e6dcea" />
            <XAxis dataKey="name" {...axis} interval={0} />
            <YAxis domain={[0, 1]} {...axis} />
            <Tooltip {...tooltip} cursor={{ fill: "#f5f0f7" }} />
            <Bar isAnimationActive={false} dataKey="before" name="Before" fill={LIGHT} radius={[6, 6, 0, 0]} barSize={28} />
            <Bar isAnimationActive={false} dataKey="after" name="After" fill={PRIMARY} radius={[6, 6, 0, 0]} barSize={28} />
          </BarChart>
        </Chart>
      </div>
    </section>
  );
}

/** Says in words how LinUCB compares with the fixed strategy, so a tie is never read as a win. */
function verdict(policies: PolicyResult[]) {
  const fixed = policies.find((p) => p.policy === "Same strategy every time");
  const linucb = policies.find((p) => p.policy === "LinUCB");
  if (usingSampleData || !fixed || !linucb) return null;
  const gap = linucb.mean_reward - fixed.mean_reward;
  const deals = `It agrees ${percent(linucb.acceptance_rate)} of deals, against ${percent(fixed.acceptance_rate)}.`;
  if (Math.abs(gap) <= Math.max(linucb.reward_std, fixed.reward_std)) {
    return `LinUCB earns about the same reward as the best single strategy. ${deals}`;
  }
  return `LinUCB earns ${gap > 0 ? "more" : "less"} reward than the best single strategy. ${deals}`;
}

function Evaluation({ data }: { data: EvaluationReport }) {
  const perRun = data.notes?.test_deals_per_seed;
  const runs = perRun
    ? `${(data.seeds * perRun).toLocaleString("en-US")} deals, in ${data.seeds} runs of ${perRun} deals each,`
    : `${data.seeds} runs`;
  const source = `${data.simulated ? "Simulated. " : ""}${runs}`;
  return (
    <section>
      <h2 className="text-2xl">Does it beat simpler choices?</h2>
      <div className="mt-5 space-y-10">
        {data.familiar_types && (
          <Comparison title="Creator types it has learned from" policies={data.familiar_types}>
            {source} with the creator types used in training. None of these deals were used to train it.
          </Comparison>
        )}
        <Comparison title="Creator types it has never seen" policies={data.policies}>
          {source} with creator types left out of training: {data.held_out_types.join(", ").toLowerCase()}.
        </Comparison>
      </div>
    </section>
  );
}

function Comparison({
  title, policies, children,
}: { title: string; policies: PolicyResult[]; children: React.ReactNode }) {
  const plusMinus = (value: number, spread: number) => `${value.toFixed(2)} ± ${spread.toFixed(2)}`;
  const summary = verdict(policies);
  return (
    <div>
      <h3 className="text-lg">{title}</h3>
      <p className="mt-1 max-w-3xl text-sm text-muted-foreground">{children}</p>
      {summary && <p className="mt-2 max-w-3xl text-sm font-semibold">{summary}</p>}
      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        <Chart title="Average reward" note="Thin lines show how much runs varied">
          <BarChart data={policies} margin={{ left: -16, right: 8 }}>
            <CartesianGrid vertical={false} stroke="#e6dcea" />
            <XAxis dataKey="policy" {...axis} interval={0} tickFormatter={(name: string) => name.replace(" strategy", "")} />
            <YAxis domain={[0, 1]} {...axis} />
            <Tooltip {...tooltip} cursor={{ fill: "#f5f0f7" }} />
            <Bar isAnimationActive={false} dataKey="mean_reward" name="Reward" fill={PRIMARY} radius={[6, 6, 0, 0]} barSize={44}>
              <ErrorBar isAnimationActive={false} dataKey="reward_std" stroke="#24142a" width={6} />
            </Bar>
          </BarChart>
        </Chart>
        <div className="overflow-x-auto rounded-2xl border bg-card p-5">
          <table className="tabular w-full text-sm">
            <caption className="mb-3 text-left font-heading text-base font-semibold">All measures</caption>
            <thead className="text-left text-muted-foreground">
              <tr>
                <th scope="col" className="pr-3 pb-2 font-normal">Measure</th>
                {policies.map((p) => (
                  <th key={p.policy} scope="col" className="pr-3 pb-2 font-normal">{p.policy}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y">
              <Measure name="Reward" values={policies.map((p) => plusMinus(p.mean_reward, p.reward_std))} />
              <Measure name="Deals agreed" values={policies.map((p) => `${percent(p.acceptance_rate)} ± ${percent(p.acceptance_std)}`)} />
              <Measure name="Within budget" values={policies.map((p) => percent(p.budget_compliance))} />
              <Measure name="Sent to brand" values={policies.map((p) => percent(p.routed_to_brand))} />
              <Measure name="Average turns" values={policies.map((p) => p.mean_turns.toFixed(1))} />
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

function Measure({ name, values }: { name: string; values: string[] }) {
  return (
    <tr>
      <th scope="row" className="py-2 pr-3 text-left font-semibold">{name}</th>
      {values.map((value, i) => (
        <td key={i} className="py-2 pr-3 whitespace-nowrap">{value}</td>
      ))}
    </tr>
  );
}

function Chart({
  title, note, wide, children,
}: { title: string; note?: string; wide?: boolean; children: React.ReactElement }) {
  return (
    <figure className={`rounded-2xl border bg-card p-5 ${wide ? "lg:col-span-2" : ""}`}>
      <figcaption>
        <span className="block font-heading text-base font-semibold">{title}</span>
        {note && <span className="text-sm text-muted-foreground">{note}</span>}
      </figcaption>
      <div className="mt-4 h-60">
        <ResponsiveContainer width="100%" height="100%">{children}</ResponsiveContainer>
      </div>
    </figure>
  );
}
