# Expense Tracker

Static expense tracker that runs directly in the browser. The live site can be deployed with Render or GitHub Pages, so you do not need to run Flask locally for normal use.

## Live site

### Render

The repository includes `render.yaml` for Render Blueprint deploys.

1. Open the Render Dashboard.
2. Click **New > Blueprint**.
3. Connect this repository:

```text
https://github.com/vuvangiang2006/expense-tracekr.git
```

4. Select the `main` branch and approve the Blueprint.

Render will build the static site from `index.html` and publish only the generated `_site` folder. After setup, every push to `main` deploys automatically.

If you created a Render **Web Service** instead of a **Blueprint/Static Site**, use these settings:

- Build Command: `pip install -r requirements.txt`
- Start Command: `gunicorn app:app`

Do not use `python app.py` on Render, because that starts Flask's development server.

### GitHub Pages

GitHub Actions also deploys the app to:

```text
https://vuvangiang2006.github.io/expense-tracekr/
```

If this is the first deploy, open the repository on GitHub, go to **Settings > Pages**, and set **Source** to **GitHub Actions**.

## How it works

- `index.html` is the production app for GitHub Pages.
- Data is saved in the browser with `localStorage`.
- `app.py` and `templates/` are kept only for the older Flask version.

## Optional local preview

You can open `index.html` directly in a browser, or run a simple static server:

```bash
python -m http.server 8000
```
