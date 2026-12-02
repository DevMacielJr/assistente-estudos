import { useState } from "react";

import { ApiError, askQuestion, type Answer } from "./api";
import { AnswerView } from "./components/AnswerView";
import { QuestionForm } from "./components/QuestionForm";
import { UploadForm } from "./components/UploadForm";

type QuestionState =
  | { kind: "idle" }
  | { kind: "loading" }
  | { kind: "answered"; answer: Answer }
  | { kind: "error"; message: string };

export function App() {
  const [state, setState] = useState<QuestionState>({ kind: "idle" });

  async function handleQuestion(question: string) {
    setState({ kind: "loading" });
    try {
      setState({ kind: "answered", answer: await askQuestion(question) });
    } catch (error) {
      const message =
        error instanceof ApiError ? error.message : "Erro inesperado ao gerar a resposta.";
      setState({ kind: "error", message });
    }
  }

  return (
    <main>
      <header>
        <h1>Assistente de Estudos</h1>
        <p className="hint">
          Pergunte sobre os PDFs das disciplinas e veja de onde veio cada resposta.
        </p>
      </header>
      <UploadForm />
      <QuestionForm
        loading={state.kind === "loading"}
        onSubmit={(question) => void handleQuestion(question)}
      />
      {state.kind === "loading" && (
        <p className="status" role="status">
          Buscando os trechos e gerando a resposta. Com um modelo local, isso pode levar alguns
          segundos.
        </p>
      )}
      {state.kind === "error" && (
        <p className="status error" role="alert">
          {state.message}
        </p>
      )}
      {state.kind === "answered" && <AnswerView answer={state.answer} />}
    </main>
  );
}
