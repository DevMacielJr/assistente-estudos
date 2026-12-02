import type { Answer, AnswerSegment, AnswerSource } from "../api";

// Trechos maiores começam recolhidos
const LONG_EXCERPT_CHARS = 300;

export function AnswerView({ answer }: { answer: Answer }) {
  return (
    <section className="card" aria-labelledby="answer-title">
      <h2 id="answer-title">Resposta</h2>
      {!answer.found_in_material && (
        <p className="notice" role="note">
          Esta resposta não tem fonte no material enviado.
        </p>
      )}
      {/* O texto é mostrado como texto, nunca como HTML */}
      <p className="answer-text">
        {answer.segments.map((segment, index) => (
          <Segment key={index} segment={segment} markUnsourced={answer.found_in_material} />
        ))}
      </p>
      {answer.found_in_material && hasUnsourcedText(answer.segments) && (
        <p className="hint">
          <span className="unsourced">Texto sublinhado</span>: sem fonte no material. Confira antes
          de usar.
        </p>
      )}
      {answer.sources.length > 0 && <SourceList sources={answer.sources} />}
    </section>
  );
}

function Segment({ segment, markUnsourced }: { segment: AnswerSegment; markUnsourced: boolean }) {
  if (segment.source_ids.length > 0) {
    return (
      <>
        {segment.text}
        {segment.source_ids.map((id) => (
          <sup key={id}>
            <a href={`#fonte-${String(id)}`} aria-label={`Fonte ${String(id)}`}>
              [{id}]
            </a>
          </sup>
        ))}
      </>
    );
  }
  // Espaços e quebras de linha entre frases não precisam de fonte
  if (markUnsourced && segment.text.trim() !== "") {
    return (
      <span className="unsourced" title="Sem fonte no material">
        {segment.text}
      </span>
    );
  }
  return <>{segment.text}</>;
}

function SourceList({ sources }: { sources: AnswerSource[] }) {
  return (
    <>
      <h3>Fontes</h3>
      <ol className="sources">
        {sources.map((source) => (
          <li key={source.id} id={`fonte-${String(source.id)}`}>
            <p className="source-title">
              <span className="source-id">[{source.id}]</span> {source.filename}, página{" "}
              {source.page}
            </p>
            {source.excerpt.length > LONG_EXCERPT_CHARS ? (
              <details>
                <summary>Ver trecho ({source.excerpt.length} caracteres)</summary>
                <blockquote>{source.excerpt}</blockquote>
              </details>
            ) : (
              <blockquote>{source.excerpt}</blockquote>
            )}
          </li>
        ))}
      </ol>
    </>
  );
}

function hasUnsourcedText(segments: AnswerSegment[]): boolean {
  return segments.some((segment) => segment.source_ids.length === 0 && segment.text.trim() !== "");
}
