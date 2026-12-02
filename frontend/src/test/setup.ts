import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// Sem as globais do Vitest, a limpeza da tela entre os testes é feita aqui
afterEach(() => {
  cleanup();
});
