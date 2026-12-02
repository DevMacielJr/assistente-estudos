import { useState, type SubmitEvent } from "react";

// Mesmo limite do backend
export const MAX_QUESTION_CHARS = 1000;

interface QuestionFormProps {
  loading: boolean;
  onSubmit: (question: string) => void;
}

export function QuestionForm({ loading, onSubmit }: QuestionFormProps) {
  const [question, setQuestion] = useState("");
  const trimmed = question.trim();

  function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (trimmed !== "" && !loading) {
      onSubmit(trimmed);
    }
  }

  return (
    <form className="card" onSubmit={handleSubmit}>
      <h2>2. Faça uma pergunta</h2>
      <label className="hint" htmlFor="question">
        A resposta usa só o material enviado e indica as páginas de onde veio.
      </label>
      <textarea
        id="question"
        rows={3}
        maxLength={MAX_QUESTION_CHARS}
        placeholder="Ex.: O que é um autômato finito determinístico?"
        value={question}
        onChange={(event) => {
          setQuestion(event.target.value);
        }}
      />
      <div className="row space-between">
        <span className="hint" aria-live="polite">
          {question.length}/{MAX_QUESTION_CHARS}
        </span>
        <button type="submit" disabled={trimmed === "" || loading}>
          {loading ? "Respondendo…" : "Perguntar"}
        </button>
      </div>
    </form>
  );
}
