# Iqana frontend

React SPA for running the three sample datasets and inspecting the reports written to `outputs/`.

## Development

From the repository root, use two terminals:

```bash
make api
make frontend-install
make frontend
```

Then open <http://localhost:5173>. Vite proxies `/api` and `/outputs` to FastAPI on port 8000.

The API is also available at <http://localhost:8000/docs>.

The frontend deliberately follows a small DDD structure:

- `modules/reports/domain`: report concepts and repository contract.
- `modules/reports/application`: use cases exposed to the UI.
- `modules/reports/infrastructure`: HTTP implementation of the repository.
- `pages`: presentation and user interaction.
