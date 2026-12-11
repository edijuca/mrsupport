# Mr.Support — Frontend

Painel administrativo para diagnóstico e monitoramento de computadores Windows.

## Tecnologias

- React 18 + TypeScript
- Vite 6
- Tailwind CSS v4 (plugin `@tailwindcss/vite`)
- React Router
- Recharts
- Radix UI (Dialog, Dropdown Menu, Label e Slot)
- Lucide React

## Desenvolvimento

```bash
npm install
npm run dev
```

O servidor de desenvolvimento usa `http://localhost:5173` e proxya `/api` para `http://127.0.0.1:8081`.

## Build e validação

```bash
npm run typecheck
npm run build
npm run preview
```

O build padrão gera `dist/`. Para validar sem sobrescrever um `dist/` já implantado:

```bash
npm run build -- --outDir .build-verificacao --emptyOutDir
```

## Configuração

Copie `.env.example` para `.env` se precisar apontar para outra base de API:

```env
VITE_API_BASE_URL=/api/v1
```

A autenticação usa cookie HttpOnly ou Bearer token. Em mutações (`POST`, `PATCH`, `PUT` e `DELETE`), o cliente envia automaticamente `X-MrSupport-CSRF: 1`.

## Nginx

Para SPA, configure o fallback de rotas:

```nginx
location / {
  try_files $uri $uri/ /index.html;
}
```
