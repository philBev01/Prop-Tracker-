# Prop firm price tracker setup (about 10 minutes, free)

1. On github.com click **New repository**. Name it `prop-tracker`, choose **Public**, click Create.
2. Click **uploading an existing file**. Drag in `scrape.py`, `my_codes.json`, `index.html` and `README.md`. Click Commit.
3. Click **Add file > Create new file**. In the name box type `.github/workflows/update.yml` (typing the slashes makes the folders). Paste in the contents of `update.yml`. Click Commit.
4. **Settings > Actions > General > Workflow permissions**: choose **Read and write permissions**, Save.
5. **Settings > Pages**: under Branch choose `main` and `/ (root)`, Save.
6. **Actions** tab > **Update prices** > **Run workflow**. Wait about a minute for the green check.
7. Your tracker is at `https://YOUR-USERNAME.github.io/prop-tracker/` (Pages can take a few minutes the first time). Bookmark it.

It then refreshes itself every 4 hours. To change or add your own codes, edit `my_codes.json` on GitHub.
