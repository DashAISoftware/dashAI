import React from "react";
import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { renderWithProviders } from "../../../test-utils/renderWithProviders";
import { CitationChip } from "./CitationChip";

const chunk = {
  key: "7_1",
  document_id: 7,
  document_name: "paper.pdf",
  document_position: 1,
  text: "The cited passage.",
  page: 4,
  citation_number: 2,
};

test("renders a focusable button labelled with its citation number", () => {
  renderWithProviders(
    <CitationChip citationNumber={2} chunk={chunk} onOpen={jest.fn()} />,
  );

  const button = screen.getByRole("button", {
    name: "View source for citation 2",
  });
  expect(button.tagName).toBe("BUTTON");

  userEvent.tab();
  expect(button).toHaveFocus();
});

test("calls onOpen with the citation number when clicked", () => {
  const onOpen = jest.fn();
  renderWithProviders(
    <CitationChip citationNumber={2} chunk={chunk} onOpen={onOpen} />,
  );

  userEvent.click(screen.getByRole("button", { name: /citation 2/i }));

  expect(onOpen).toHaveBeenCalledWith(2);
});

test("shows the document, page and excerpt on hover", async () => {
  renderWithProviders(
    <CitationChip citationNumber={2} chunk={chunk} onOpen={jest.fn()} />,
  );

  userEvent.hover(screen.getByRole("button", { name: /citation 2/i }));

  expect(await screen.findByText("paper.pdf")).toBeInTheDocument();
  expect(screen.getByText("Page 4")).toBeInTheDocument();
  expect(screen.getByText("The cited passage.")).toBeInTheDocument();
});
