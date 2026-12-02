import { describe, expect, it, vi } from "vitest";

import { ApiError, askQuestion, uploadDocument } from "./api";
import { mockFetch, mockFetchFailure } from "./test/fetch";

describe("askQuestion", () => {
  it("envia a pergunta em JSON e devolve a resposta", async () => {
    const answer = { found_in_material: true, segments: [], sources: [] };
    const fetchMock = mockFetch(200, answer);

    await expect(askQuestion("O que é um AFD?")).resolves.toEqual(answer);

    expect(fetchMock).toHaveBeenCalledWith("/api/questions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question: "O que é um AFD?" }),
    });
  });

  it("usa a mensagem de erro do backend", async () => {
    mockFetch(503, { detail: "Não foi possível conectar ao Ollama." });

    await expect(askQuestion("pergunta")).rejects.toEqual(
      new ApiError("Não foi possível conectar ao Ollama.", 503),
    );
  });

  it("não mostra a lista de validação do FastAPI, que vem em inglês", async () => {
    mockFetch(422, { detail: [{ msg: "Field required" }] });

    await expect(askQuestion("pergunta")).rejects.toThrow("A API recusou os dados enviados.");
  });

  it("explica um erro sem corpo JSON", async () => {
    vi.stubGlobal("fetch", () => Promise.resolve(new Response("<html>", { status: 502 })));

    await expect(askQuestion("pergunta")).rejects.toThrow("HTTP 502");
  });

  it("explica quando a API não responde", async () => {
    mockFetchFailure();

    const error: unknown = await askQuestion("pergunta").catch((caught: unknown) => caught);

    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ status: 0 });
  });
});

describe("uploadDocument", () => {
  it("envia o arquivo no campo file", async () => {
    const fetchMock = mockFetch(201, { filename: "aula.pdf" });
    const file = new File(["%PDF-1.7"], "aula.pdf", { type: "application/pdf" });

    await uploadDocument(file);

    const [path, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(path).toBe("/api/documents");
    expect(init.method).toBe("POST");
    expect((init.body as FormData).get("file")).toBe(file);
  });
});
