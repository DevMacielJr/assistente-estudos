import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { Answer } from "../api";
import { AnswerView } from "./AnswerView";

const SOURCE = { id: 1, filename: "aula.pdf", page: 23, excerpt: "Máquina de estados finitos." };

describe("AnswerView", () => {
  it("liga cada parte às fontes, com arquivo, página e trecho", () => {
    const answer: Answer = {
      found_in_material: true,
      segments: [
        { text: "Um AFD é uma máquina de estados.", source_ids: [1] },
        { text: " ", source_ids: [] },
        { text: "Outra frase.", source_ids: [1, 2] },
      ],
      sources: [SOURCE, { id: 2, filename: "aula.pdf", page: 42, excerpt: "Definição" }],
    };

    render(<AnswerView answer={answer} />);

    expect(screen.getAllByRole("link", { name: "Fonte 1" })).toHaveLength(2);
    expect(screen.getByRole("link", { name: "Fonte 2" })).toHaveAttribute("href", "#fonte-2");
    expect(screen.getByText("aula.pdf, página 23", { exact: false })).toBeInTheDocument();
    expect(screen.getByText("Máquina de estados finitos.")).toBeInTheDocument();
    // O espaço entre as frases não é marcado como sem fonte
    expect(screen.queryByTitle("Sem fonte no material")).not.toBeInTheDocument();
  });

  it("marca o texto sem fonte e explica a marcação", () => {
    const answer: Answer = {
      found_in_material: true,
      segments: [
        { text: "Com fonte.", source_ids: [1] },
        { text: " Sem fonte.", source_ids: [] },
      ],
      sources: [SOURCE],
    };

    render(<AnswerView answer={answer} />);

    expect(screen.getByTitle("Sem fonte no material")).toHaveTextContent("Sem fonte.");
    expect(screen.getByText("Texto sublinhado")).toBeInTheDocument();
  });

  it("avisa quando o material não responde, sem sublinhar tudo", () => {
    const answer: Answer = {
      found_in_material: false,
      segments: [{ text: "O material enviado não traz informações.", source_ids: [] }],
      sources: [],
    };

    render(<AnswerView answer={answer} />);

    expect(screen.getByRole("note")).toHaveTextContent("não tem fonte no material");
    expect(screen.queryByTitle("Sem fonte no material")).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Fontes" })).not.toBeInTheDocument();
  });

  it("recolhe trechos longos", () => {
    const answer: Answer = {
      found_in_material: true,
      segments: [{ text: "Frase.", source_ids: [1] }],
      sources: [{ ...SOURCE, excerpt: "x".repeat(400) }],
    };

    render(<AnswerView answer={answer} />);

    expect(screen.getByText("Ver trecho (400 caracteres)")).toBeInTheDocument();
  });

  it("mostra texto com aparência de HTML como texto", () => {
    const answer: Answer = {
      found_in_material: true,
      segments: [{ text: "<b>negrito</b>", source_ids: [1] }],
      sources: [SOURCE],
    };

    const { container } = render(<AnswerView answer={answer} />);

    expect(screen.getByText("<b>negrito</b>")).toBeInTheDocument();
    expect(container.querySelector("b")).toBeNull();
  });
});
