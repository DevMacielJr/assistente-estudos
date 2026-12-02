/** Chamadas à API do backend. Os tipos seguem os schemas do FastAPI. */

export interface DocumentSummary {
  id: string;
  filename: string;
  page_count: number;
  pages_without_text: number[];
  chunk_count: number;
  created_at: string;
}

export interface AnswerSegment {
  text: string;
  /** Vazio quando a parte não tem fonte no material. */
  source_ids: number[];
}

export interface AnswerSource {
  id: number;
  filename: string;
  /** Posição no PDF, a partir de 1. */
  page: number;
  excerpt: string;
}

export interface Answer {
  found_in_material: boolean;
  segments: AnswerSegment[];
  sources: AnswerSource[];
}

/** Erro com uma mensagem que pode ser mostrada ao usuário. */
export class ApiError extends Error {
  /** 0 quando a API não respondeu. */
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function uploadDocument(file: File): Promise<DocumentSummary> {
  const body = new FormData();
  body.append("file", file);
  return request<DocumentSummary>("/api/documents", { method: "POST", body });
}

export function askQuestion(question: string): Promise<Answer> {
  return request<Answer>("/api/questions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
}

async function request<T>(path: string, init: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, init);
  } catch {
    throw new ApiError(
      "Não foi possível conectar à API. Verifique se o backend está em execução.",
      0,
    );
  }

  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(errorMessage(body, response.status), response.status);
  }
  // O formato é garantido pelos schemas do backend
  return body as T;
}

/** Usa a mensagem do backend quando ela existe. */
function errorMessage(body: unknown, status: number): string {
  if (typeof body === "object" && body !== null && "detail" in body) {
    if (typeof body.detail === "string") {
      return body.detail;
    }
    // Erros de validação do FastAPI trazem uma lista em inglês
    return "A API recusou os dados enviados.";
  }
  return `A API respondeu com um erro inesperado (HTTP ${String(status)}).`;
}
