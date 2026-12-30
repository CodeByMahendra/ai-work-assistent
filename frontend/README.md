# AI Work Assistant — Frontend

Modern dark-first AI productivity dashboard built with **Next.js (App Router)**, **React**, **TypeScript**, **Tailwind CSS**, **shadcn/ui**, **React Hook Form**, **Zod**, **Lucide React**, and **React Markdown**.

## Setup & Commands (Windows PowerShell)

```powershell
cd "frontend"
Copy-Item .env.example .env.local
npm install
npm run dev
```

Open `http://localhost:3000`.

### Environment Variables

```env
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000
```

### Type Check & Production Build

```powershell
npm run typecheck
npm run build
npm run start
```
