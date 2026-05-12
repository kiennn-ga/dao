# Expense Tracker

Static expense tracker that runs directly in the browser. The live site is deployed with GitHub Pages, so you do not need to run Flask locally for normal use.

## Live site

After pushing to `main`, GitHub Actions deploys the app to:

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
