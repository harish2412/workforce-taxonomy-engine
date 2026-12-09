import { fireEvent, render, screen } from "@testing-library/react";
import * as Tooltip from "@radix-ui/react-tooltip";
import { fromLive, LivePlanResponse } from "@/schemas/plan";
import { PlanResult } from "@/components/planner/plan-result";
import type { PlannerRef } from "@/components/planner/types";
import { FIXTURE_LIVE_PLAN } from "../fixtures/plans";

vi.mock("@/components/planner/plan-graph", () => ({ PlanGraph: () => <div data-testid="plan-graph" /> }));

const refd: PlannerRef = {
  tasks: {}, skills: {}, taskEvidence: {}, edges: {}, threshold: 0.609, scopeRule: "fixture rule",
  activeConfig: { alpha: 0.75, coocWeight: 0.5, llmDecomposition: false }, goldHeadline: { taskHit3: null, skillHit3: null },
};

describe("PlanResult (synthetic fixture)", () => {
  it("renders every score, the skill decomposition and, on request, evidence from the response", () => {
    render(<Tooltip.Provider><PlanResult plan={fromLive(LivePlanResponse.parse(FIXTURE_LIVE_PLAN))} refd={refd} /></Tooltip.Provider>);
    expect(screen.getByText("Live plan from the inference API")).toBeInTheDocument();
    expect(screen.getByText("Fixture task A")).toBeInTheDocument();
    expect(screen.getByText("direct 0.200")).toBeInTheDocument();
    expect(screen.getByText("via tasks 0.100")).toBeInTheDocument();
    expect(screen.getByText("via Fixture task A")).toBeInTheDocument();
    // evidence is progressive: it opens in the contextual drawer
    expect(screen.queryByText(/fixture quote/)).not.toBeInTheDocument();
    fireEvent.click(screen.getAllByRole("button", { name: /Evidence ·/ })[0]!);
    expect(screen.getByRole("dialog", { name: "Supporting evidence" })).toBeInTheDocument();
    expect(screen.getByText(/fixture quote/)).toBeInTheDocument();
    expect(screen.getByText("Partial")).toBeInTheDocument();
  });
});
