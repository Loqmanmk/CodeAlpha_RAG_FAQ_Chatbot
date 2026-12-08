# Deployment

**Frontend on Vercel, backend on Hugging Face Spaces (Docker).** Vercel forwards `/api/*` to the backend, so the browser only ever talks to one origin. That keeps the strict CSP (`connect-src 'self'`) and the `SameSite=Strict` admin cookie working without CORS.

```mermaid
flowchart LR
    U[Browser] -->|HTTPS| V[Vercel<br/>static React app]
    V -->|/api/* rewrite| H[Hugging Face Space<br/>FastAPI container]
    H -->|optional| L[(LLM provider<br/>Groq / OpenAI)]
```

Why Hugging Face for the backend: the free CPU Space has enough memory for PyTorch, spaCy and the embedding model. Render works too (`render.yaml`), but its free plan (512 MB) is too small: use the 2 GB "standard" plan.

## 1. Backend: Hugging Face Space

1. Create a Space at huggingface.co/new-space: **SDK: Docker**, template **Blank**, hardware **CPU basic**.
2. In the Space's **Settings → Variables and secrets**, add:

   | Name | Type | Value |
   |---|---|---|
   | `APP_ENVIRONMENT` | variable | `production` |
   | `APP_CORS_ORIGINS` | variable | `["https://<your-app>.vercel.app"]` |
   | `FORWARDED_ALLOW_IPS` | variable | `*` |
   | `APP_ADMIN_USERNAME` | secret | from `make admin-credentials` |
   | `APP_ADMIN_PASSWORD_HASH` | secret | from `make admin-credentials` (**without** the single quotes) |
   | `APP_JWT_SECRET` | secret | from `make admin-credentials` (without the quotes) |

   Optional, for AI-written answers: `APP_LLM_PROVIDER` (`groq` or `openai`), `APP_LLM_MODEL`, and the secret `APP_LLM_API_KEY`.

3. In your **GitHub repository → Settings → Secrets and variables → Actions**, add the secret `HF_TOKEN` (a Hugging Face token with *write* access) and the variable `HF_SPACE` (`your-user/your-space`).
4. In **Actions**, run **Deploy backend to Hugging Face Spaces**. It copies `backend/` (without tests) to the Space, and Hugging Face builds the production image.
5. When the build finishes, check `https://<your-user>-<your-space>.hf.space/api/v1/health`. The first start downloads the models and takes 1–2 minutes.

## 2. Frontend: Vercel

1. In `frontend/vercel.json`, replace `https://YOUR-HF-USER-YOUR-SPACE.hf.space` with your Space URL, and commit.
2. On vercel.com: **Add New → Project**, import the repository, and set **Root Directory** to `frontend`. Vercel reads the rest from `vercel.json` (pnpm, Vite build, SPA routing, security headers).
3. Deploy, then open `https://<your-app>.vercel.app` and `/admin`.

## Good to know

- **Free Space storage is temporary.** The SQLite database lives in the container, so admin edits are lost when the Space restarts, and the curated seed comes back. For durable edits, attach Hugging Face storage to `/data`, or use Render with its disk (`render.yaml`).
- **Rate limiting behind two proxies.** With `FORWARDED_ALLOW_IPS=*` the backend trusts the forwarded client address. That works for this demo, but a determined client can spoof it. For a production service, restrict it to the proxies' addresses or rate-limit at the edge.
- **Streaming through Vercel.** If Vercel buffers the rewritten stream, AI-written answers appear all at once at the end instead of word by word. They are still complete and correct.
- **Sleeping Spaces.** Free Spaces sleep when unused. The first request after a pause waits for the container to start.
