# Putting the app on your phone

The app is a static site: the `web/` folder, with no build step and no server. Any static host works. Pick one option.

**Before you start:** this folder was built on the Accenture laptop. Pushing to a personal GitHub or Vercel account from a corporate device may fall under Accenture's acceptable-use rules, so that's your call. The repo contains no client data. The exam-guide text in `content/source/` is git-ignored and stays local.

## Option A: GitHub Pages (recommended, free)

Uses a **public** repo. Free GitHub accounts can only serve Pages from public repos. The questions are original practice items, not exam content.

| Step | What to do |
|---|---|
| 1 | On github.com (personal account): **New repository**, e.g. `architect-academy`, Public, no README |
| 2 | In Terminal: `cd ~/Developer/claude-architect-academy` then `git remote add origin https://github.com/<you>/architect-academy.git` then `git push -u origin main`. Git asks you to sign in; use a personal access token as the password if prompted |
| 3 | On github.com: repo **Settings > Pages > Build and deployment > Source: GitHub Actions** |
| 4 | Wait about a minute (Actions tab shows "Deploy to GitHub Pages"). Your URL is `https://<you>.github.io/architect-academy/` |
| 5 | On the phone: open the URL in Safari (iPhone) or Chrome (Android), then Share > **Add to Home Screen** |

Updating later: edit `content/`, run `python3 tools/build.py`, commit, push. Pages redeploys automatically and the app picks up new content the next time you open it online.

**No git push possible from this laptop?** Use github.com in a browser instead: create the repo, then **Add file > Upload files** and drag in the whole project folder contents (including the hidden `.github` folder; on macOS press Cmd+Shift+. in Finder to show it). Then do steps 3 to 5.

## Option B: Vercel

| Step | What to do |
|---|---|
| 1 | Push to GitHub as in Option A steps 1 and 2 (the repo can be private here) |
| 2 | vercel.com > **Add New > Project** > import the repo |
| 3 | Set **Root Directory** to `web`, Framework preset **Other**, no build command. Deploy |

## Option C: Netlify Drop (no git at all)

Go to app.netlify.com/drop, sign in, and drag the `web` folder onto the page. You get a URL straight away. To update, drag the folder again.

## Cross-device sync (after deploying)

| Step | What to do |
|---|---|
| 1 | github.com > Settings > Developer settings > **Personal access tokens (classic)** > Generate. Tick only **gist**. Pick an expiry |
| 2 | Laptop app: **More > Settings and sync** > paste token > Connect. This creates a private gist holding your progress |
| 3 | Phone app: same screen, same token > Connect. It finds the same gist and merges |

Progress is stored as a list of events, and each device merges the other's, so studying on both on the same day is safe. Store the token somewhere safe (it can read and write your gists). If you lose a device, revoke the token on GitHub.

Note: progress saved on `file://` (opening `index.html` directly) and on the deployed URL are separate browser storage areas. Turn on sync in both, or use **Settings > Backup** to move progress across.
