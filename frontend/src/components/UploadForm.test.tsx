import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { mockFetch } from "../test/fetch";
import { MAX_FILE_BYTES, UploadForm } from "./UploadForm";

function pdf(name = "aula.pdf", size = 10): File {
  const file = new File(["%PDF-1.7"], name, { type: "application/pdf" });
  Object.defineProperty(file, "size", { value: size });
  return file;
}

async function choose(file: File) {
  // applyAccept: false permite testar a recusa de arquivos que não são PDF
  const user = userEvent.setup({ applyAccept: false });
  await user.upload(screen.getByLabelText("Arquivo PDF"), file);
  await user.click(screen.getByRole("button", { name: "Enviar" }));
}

describe("UploadForm", () => {
  it("mostra o resumo do documento salvo", async () => {
    mockFetch(201, {
      id: "1",
      filename: "aula.pdf",
      page_count: 53,
      pages_without_text: [4, 9],
      chunk_count: 51,
      created_at: "2026-12-02T12:00:00Z",
    });
    render(<UploadForm />);

    await choose(pdf());

    expect(await screen.findByText(/53 páginas e 51 trechos salvos/)).toBeInTheDocument();
    expect(screen.getByText(/Páginas sem texto, fora da busca: 4, 9/)).toBeInTheDocument();
  });

  it("mostra a mensagem de erro do backend", async () => {
    mockFetch(409, { detail: "Este arquivo já foi enviado." });
    render(<UploadForm />);

    await choose(pdf());

    expect(await screen.findByRole("alert")).toHaveTextContent("Este arquivo já foi enviado.");
  });

  it.each([
    [
      "não é PDF",
      new File(["texto"], "notas.txt", { type: "text/plain" }),
      "Escolha um arquivo PDF.",
    ],
    ["grande demais", pdf("grande.pdf", MAX_FILE_BYTES + 1), "limite de 20 MB"],
  ])("recusa arquivo que %s sem chamar a API", async (_case, file, message) => {
    const fetchMock = mockFetch(201, {});
    render(<UploadForm />);

    await choose(file);

    expect(screen.getByRole("alert")).toHaveTextContent(message);
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
