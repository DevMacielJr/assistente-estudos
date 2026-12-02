import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { App } from "./App";
import { mockFetch } from "./test/fetch";

async function ask(question: string) {
  await userEvent.type(screen.getByRole("textbox"), question);
  await userEvent.click(screen.getByRole("button", { name: "Perguntar" }));
}

describe("App", () => {
  it("mostra a resposta com as fontes", async () => {
    mockFetch(200, {
      found_in_material: true,
      segments: [{ text: "Um AFD é uma máquina de estados.", source_ids: [1] }],
      sources: [{ id: 1, filename: "aula.pdf", page: 23, excerpt: "Máquina de estados" }],
    });
    render(<App />);

    await ask("O que é um AFD?");

    expect(await screen.findByRole("heading", { name: "Resposta" })).toBeInTheDocument();
    expect(screen.getByText("Um AFD é uma máquina de estados.")).toBeInTheDocument();
    expect(screen.getByText(/aula\.pdf, página 23/)).toBeInTheDocument();
  });

  it("mostra o erro da API", async () => {
    mockFetch(503, { detail: "Não foi possível conectar ao Ollama." });
    render(<App />);

    await ask("O que é um AFD?");

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Não foi possível conectar ao Ollama.",
    );
    expect(screen.queryByRole("heading", { name: "Resposta" })).not.toBeInTheDocument();
  });
});
