import { render, screen, fireEvent } from "@testing-library/react";
import { HighlightedText } from "@/components/common/highlighted-text";

const layers = [
  { kind: "task", color: "red", label: "Duties" },
  { kind: "skill", color: "blue", label: "Skills" },
];

describe("HighlightedText", () => {
  it("renders spans as marks and reports clicks", () => {
    const onSelect = vi.fn();
    const { container } = render(
      <HighlightedText text="Lead the audit team" annotations={[{ id: "s1", start: 9, end: 14, kind: "skill" }]} layers={layers} onSelect={onSelect} />,
    );
    const mark = container.querySelector("mark.hl")!;
    expect(mark).toHaveTextContent("audit");
    fireEvent.click(mark);
    expect(onSelect).toHaveBeenCalledWith("s1");
  });
  it("never interprets posting text as HTML", () => {
    const { container } = render(<HighlightedText text={'<img src=x onerror="alert(1)">'} annotations={[]} layers={layers} />);
    expect(container.querySelector("img")).toBeNull();
    expect(screen.getByText(/<img/)).toBeInTheDocument();
  });
  it("hides annotations whose layer is switched off", () => {
    const { container } = render(<HighlightedText text="abc def" annotations={[{ id: "r", start: 0, end: 3, kind: "rule" }]} layers={layers} />);
    expect(container.querySelector("mark")).toBeNull();
  });
});
