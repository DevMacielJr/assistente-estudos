# Ambiente de desenvolvimento do front-end, com o servidor do Vite
FROM node:26.13.1-trixie-slim

# O usuário node pode gravar o cache do Vite e do Vitest em node_modules
RUN mkdir /app && chown node:node /app
WORKDIR /app
USER node

# As dependências ficam em uma camada própria, refeita só quando o lock muda
COPY --chown=node:node package.json package-lock.json ./
RUN npm ci

COPY --chown=node:node . .

EXPOSE 5173
# 0.0.0.0: aceita conexões vindas de fora do contêiner
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
