import { useState, type SubmitEvent } from "react";

import { ApiError, uploadDocument, type DocumentSummary } from "../api";

// Mesmo limite do backend, conferido antes do envio para avisar mais cedo
export const MAX_FILE_BYTES = 20 * 1024 * 1024;

type Status =
  | { kind: "idle" }
  | { kind: "sending" }
  | { kind: "done"; document: DocumentSummary }
  | { kind: "error"; message: string };

export function UploadForm() {
  const [file, setFile] = useState<File | null>(null);
  const [status, setStatus] = useState<Status>({ kind: "idle" });

  async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (file === null) {
      return;
    }
    const problem = validate(file);
    if (problem !== null) {
      setStatus({ kind: "error", message: problem });
      return;
    }

    setStatus({ kind: "sending" });
    try {
      setStatus({ kind: "done", document: await uploadDocument(file) });
    } catch (error) {
      setStatus({ kind: "error", message: messageOf(error) });
    }
  }

  const sending = status.kind === "sending";
  return (
    <form className="card" onSubmit={(event) => void handleSubmit(event)}>
      <h2>1. Envie um PDF</h2>
      <p className="hint">
        Slides, apostilas ou listas com texto selecionável, até 20 MB. O texto do PDF é enviado à
        Voyage AI para gerar os embeddings.
      </p>
      <div className="row">
        <input
          type="file"
          accept=".pdf,application/pdf"
          aria-label="Arquivo PDF"
          disabled={sending}
          onChange={(event) => {
            setFile(event.target.files?.[0] ?? null);
            setStatus({ kind: "idle" });
          }}
        />
        <button type="submit" disabled={file === null || sending}>
          {sending ? "Processando…" : "Enviar"}
        </button>
      </div>
      <UploadStatus status={status} />
    </form>
  );
}

function UploadStatus({ status }: { status: Status }) {
  switch (status.kind) {
    case "idle":
      return null;
    case "sending":
      return (
        <p className="status" role="status">
          Lendo o PDF e gerando os embeddings. Isso pode levar alguns segundos.
        </p>
      );
    case "error":
      return (
        <p className="status error" role="alert">
          {status.message}
        </p>
      );
    case "done": {
      const { filename, page_count, chunk_count, pages_without_text } = status.document;
      return (
        <p className="status success" role="status">
          <strong>{filename}</strong>: {page_count} páginas e {chunk_count} trechos salvos.
          {pages_without_text.length > 0 &&
            ` Páginas sem texto, fora da busca: ${pages_without_text.join(", ")}.`}
        </p>
      );
    }
  }
}

function validate(file: File): string | null {
  const isPdf = file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
  if (!isPdf) {
    return "Escolha um arquivo PDF.";
  }
  if (file.size > MAX_FILE_BYTES) {
    return "O arquivo passa do limite de 20 MB.";
  }
  return null;
}

function messageOf(error: unknown): string {
  return error instanceof ApiError ? error.message : "Erro inesperado ao enviar o arquivo.";
}
