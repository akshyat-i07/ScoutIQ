# Local startup and troubleshooting

In VS Code, choose **Tasks: Run Task → ScoutIQ: Start All**. This explicitly starts both services in dedicated integrated terminals. The frontend task waits for the backend health endpoint before starting Vite. To launch independently, run the following commands in separate integrated PowerShell terminals.

```powershell
.\start-backend.ps1
.\start-frontend.ps1
```

The backend listens at `http://127.0.0.1:8001` and Vite at `http://127.0.0.1:5173`. Both scripts run in the foreground. If a healthy ScoutIQ instance already owns the port, the script reports it and returns. If you need to restart a service, press Ctrl+C in its terminal and run its startup command again. For another application's listener, release the port yourself or use an explicit override. The old combined script displays the VS Code task instructions.

Uvicorn watches only `scoutiq_api`, `scoutiq_db` and `scoutiq_ingest`. The default installation polls Python files in those folders. Vite uses hot module replacement. Changes to `.env` or startup flags require a user-initiated backend restart.

Save the Gemini key once in the ignored project-root `.env` using `GEMINI_API_KEY`. FastAPI finds this file from its application path. Explicit environment variables take precedence. The PowerShell backend launcher sets the selected database URL using the existing Windows-encrypted PostgreSQL credential. Direct Uvicorn uses the existing explicit or dotenv database URL. `.env.example` is a template. PostgreSQL must already be running. The default launch never switches to synthetic data.

The backend window shows timestamped configuration, request IDs, provider diagnostics, validation and recruitment timings. Vite shows dev server startup, compilation and hot reload. Browser JavaScript exceptions are visible in browser developer tools. The local `GET /api/v1/ai/status` endpoint reads in-process Gemini status without contacting the provider. A configured key can be unverified until the first successful call.

To explicitly verify connectivity with one synthetic JSON prompt, run `.venv/Scripts/python.exe -m scoutiq_api.gemini`. This is a live provider call. The normal status endpoint is local only.

Authentication and permission errors require checking the key and project settings. Model errors require checking `GEMINI_MODEL`. A schema rejection is a developer issue and the backend log identifies its category. Quota errors require checking the project's allowance. Temporary rate limits, transport failures, timeouts and provider outages can be retried within the configured attempt and delay limits. Manual recruitment stays available during Gemini failures.
