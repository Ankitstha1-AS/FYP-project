import { fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";

import { StarRating } from "../components/StarRating";

/** A parent that keeps the value, as the movie page does. */
function Controlled({
  initial,
  onChange,
}: {
  initial: number | null;
  onChange: (v: number) => void;
}) {
  const [value, setValue] = useState(initial);
  return (
    <StarRating
      value={value}
      onChange={(next) => {
        setValue(next);
        onChange(next);
      }}
    />
  );
}

describe("StarRating", () => {
  it("offers ten labelled half-star choices in a named radio group", () => {
    render(<StarRating value={null} onChange={vi.fn()} />);

    expect(screen.getByRole("radiogroup", { name: "Your rating" })).toBeInTheDocument();
    const labels = screen.getAllByRole("radio").map((radio) => radio.getAttribute("aria-label"));
    expect(labels).toEqual([
      "Rate 0.5 out of 5",
      "Rate 1 out of 5",
      "Rate 1.5 out of 5",
      "Rate 2 out of 5",
      "Rate 2.5 out of 5",
      "Rate 3 out of 5",
      "Rate 3.5 out of 5",
      "Rate 4 out of 5",
      "Rate 4.5 out of 5",
      "Rate 5 out of 5",
    ]);
  });

  it("calls onChange with the clicked half step", () => {
    const onChange = vi.fn();
    render(<StarRating value={null} onChange={onChange} />);

    fireEvent.click(screen.getByRole("radio", { name: "Rate 3.5 out of 5" }));

    expect(onChange).toHaveBeenCalledWith(3.5);
  });

  it("marks the current value as checked and makes it the only tab stop", () => {
    render(<StarRating value={3} onChange={vi.fn()} />);

    const current = screen.getByRole("radio", { name: "Rate 3 out of 5" });
    expect(current).toHaveAttribute("aria-checked", "true");
    expect(current).toHaveAttribute("tabindex", "0");
    const others = screen.getAllByRole("radio").filter((radio) => radio !== current);
    others.forEach((radio) => {
      expect(radio).toHaveAttribute("aria-checked", "false");
      expect(radio).toHaveAttribute("tabindex", "-1");
    });
  });

  it("makes the first star the tab stop when unrated", () => {
    render(<StarRating value={null} onChange={vi.fn()} />);

    expect(screen.getByRole("radio", { name: "Rate 0.5 out of 5" })).toHaveAttribute(
      "tabindex",
      "0",
    );
  });

  it("moves in half steps with the arrow keys and follows focus", () => {
    const onChange = vi.fn();
    render(<Controlled initial={3} onChange={onChange} />);

    fireEvent.keyDown(screen.getByRole("radio", { name: "Rate 3 out of 5" }), {
      key: "ArrowRight",
    });
    expect(onChange).toHaveBeenLastCalledWith(3.5);
    const focused = screen.getByRole("radio", { name: "Rate 3.5 out of 5" });
    expect(focused).toHaveFocus();
    expect(focused).toHaveAttribute("aria-checked", "true");

    fireEvent.keyDown(focused, { key: "ArrowLeft" });
    fireEvent.keyDown(document.activeElement as Element, { key: "ArrowDown" });
    expect(onChange).toHaveBeenLastCalledWith(2.5);
    expect(screen.getByRole("radio", { name: "Rate 2.5 out of 5" })).toHaveFocus();
  });

  it("jumps to the ends with Home and End and never leaves 0.5–5", () => {
    const onChange = vi.fn();
    render(<Controlled initial={2} onChange={onChange} />);

    fireEvent.keyDown(screen.getByRole("radio", { name: "Rate 2 out of 5" }), { key: "End" });
    expect(onChange).toHaveBeenLastCalledWith(5);
    fireEvent.keyDown(document.activeElement as Element, { key: "ArrowRight" });
    expect(onChange).toHaveBeenLastCalledWith(5);

    fireEvent.keyDown(document.activeElement as Element, { key: "Home" });
    expect(onChange).toHaveBeenLastCalledWith(0.5);
    fireEvent.keyDown(document.activeElement as Element, { key: "ArrowLeft" });
    expect(onChange).toHaveBeenLastCalledWith(0.5);
  });

  it("selects the focused star with Space", () => {
    const onChange = vi.fn();
    render(<StarRating value={null} onChange={onChange} />);

    fireEvent.keyDown(screen.getByRole("radio", { name: "Rate 0.5 out of 5" }), { key: " " });

    expect(onChange).toHaveBeenCalledWith(0.5);
  });

  it("ignores input when disabled", () => {
    const onChange = vi.fn();
    render(<StarRating value={2} onChange={onChange} disabled />);

    fireEvent.click(screen.getByRole("radio", { name: "Rate 4 out of 5" }));
    fireEvent.keyDown(screen.getByRole("radio", { name: "Rate 2 out of 5" }), { key: "End" });

    expect(onChange).not.toHaveBeenCalled();
    expect(screen.getByRole("radiogroup")).toHaveAttribute("aria-disabled", "true");
  });

  it("renders a labelled, non-interactive image in read-only mode", () => {
    const { rerender } = render(<StarRating value={4.5} readOnly />);

    expect(screen.getByRole("img", { name: "Rated 4.5 out of 5" })).toBeInTheDocument();
    expect(screen.queryByRole("radio")).not.toBeInTheDocument();

    rerender(<StarRating value={null} readOnly />);
    expect(screen.getByRole("img", { name: "Not rated" })).toBeInTheDocument();
  });
});
