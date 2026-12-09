import { render, screen } from "@testing-library/react";
import * as Tooltip from "@radix-ui/react-tooltip";
import { Meter } from "@/components/ui/misc";
import { ScopeBadge, ScoreGauge } from "@/components/planner/status";
import { Stat } from "@/components/common/page";

const wrap = (n: React.ReactNode) => render(<Tooltip.Provider>{n}</Tooltip.Provider>);

describe("primitives", () => {
  it("Meter renders an unavailable value as hatched, not as zero", () => {
    render(<Meter value={null} label="coverage" />);
    const m = screen.getByRole("meter", { name: "coverage" });
    expect(m).not.toHaveAttribute("aria-valuenow");
    expect(m.firstChild).toBeNull();
  });
  it("ScopeBadge shows glyph and label (not colour alone)", () => {
    wrap(<ScopeBadge status="out_of_scope" />);
    expect(screen.getByText("Out of scope")).toBeInTheDocument();
    expect(screen.getByText("○")).toBeInTheDocument();
  });
  it("ScoreGauge prints an em dash when no score was recorded", () => {
    render(<ScoreGauge score={null} threshold={0.609} />);
    expect(screen.getByText("—")).toBeInTheDocument();
    expect(screen.getByText(/0\.609/)).toBeInTheDocument();
  });
  it("Stat renders value and sub-label", () => {
    render(<Stat label="Postings" value="400" sub="19 families" />);
    expect(screen.getByText("400")).toBeInTheDocument();
    expect(screen.getByText("19 families")).toBeInTheDocument();
  });
});
