import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { QuestionForm } from "./QuestionForm";

describe("QuestionForm", () => {
  it("só permite enviar uma pergunta com texto", async () => {
    const onSubmit = vi.fn();
    render(<QuestionForm loading={false} onSubmit={onSubmit} />);
    const button = screen.getByRole("button", { name: "Perguntar" });

    expect(button).toBeDisabled();
    await userEvent.type(screen.getByRole("textbox"), "   ");
    expect(button).toBeDisabled();
  });

  it("envia a pergunta sem espaços nas pontas", async () => {
    const onSubmit = vi.fn();
    render(<QuestionForm loading={false} onSubmit={onSubmit} />);

    await userEvent.type(screen.getByRole("textbox"), "  O que é um AFD?  ");
    await userEvent.click(screen.getByRole("button", { name: "Perguntar" }));

    expect(onSubmit).toHaveBeenCalledWith("O que é um AFD?");
    expect(screen.getByText("19/1000")).toBeInTheDocument();
  });

  it("bloqueia o envio enquanto responde", () => {
    render(<QuestionForm loading onSubmit={vi.fn()} />);

    expect(screen.getByRole("button", { name: "Respondendo…" })).toBeDisabled();
  });
});
